from datetime import date, timedelta

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.db.models import F, Q
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from accounts.tokens import make_digest_unsubscribe_token
from digests.models import DigestDelivery
from digests.services import get_weekly_top_movies


MAX_RETRIES = 3
MAX_ATTEMPTS = MAX_RETRIES + 1
RETRY_WINDOW_DAYS = 7
PROCESSING_TIMEOUT_MINUTES = 15


def get_period_start():
    """Return the Monday date for the current week."""

    today = timezone.localdate()
    return today - timedelta(days=today.weekday())


def claim_delivery(delivery):
    """Atomically claim a delivery for one worker."""

    now = timezone.now()
    stale_before = now - timedelta(
        minutes=PROCESSING_TIMEOUT_MINUTES,
    )

    return DigestDelivery.objects.filter(
        pk=delivery.pk,
        attempt_count__lt=MAX_ATTEMPTS,
    ).filter(
        Q(
            status__in=[
                DigestDelivery.Status.PENDING,
                DigestDelivery.Status.FAILED,
            ],
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__lt=stale_before,
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__isnull=True,
        )
    ).update(
        status=DigestDelivery.Status.PROCESSING,
        processing_started_at=now,
        attempt_count=F("attempt_count") + 1,
        last_error="",
    ) == 1


def abandon_expired_deliveries():
    """Abandon eligible deliveries after their seven-day retry window."""

    today = timezone.localdate()
    expired_period = today - timedelta(
        days=RETRY_WINDOW_DAYS,
    )

    stale_before = timezone.now() - timedelta(
        minutes=PROCESSING_TIMEOUT_MINUTES,
    )

    return DigestDelivery.objects.filter(
        period_start__lte=expired_period,
    ).filter(
        Q(
            status__in=[
                DigestDelivery.Status.PENDING,
                DigestDelivery.Status.FAILED,
            ],
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__lt=stale_before,
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__isnull=True,
        )
    ).update(
        status=DigestDelivery.Status.ABANDONED,
        processing_started_at=None,
        last_error="Retry window expired.",
    )


def abandon_exhausted_deliveries():
    """Abandon deliveries that have exhausted all attempts."""

    stale_before = timezone.now() - timedelta(
        minutes=PROCESSING_TIMEOUT_MINUTES,
    )

    return DigestDelivery.objects.filter(
        attempt_count__gte=MAX_ATTEMPTS,
    ).filter(
        Q(
            status__in=[
                DigestDelivery.Status.PENDING,
                DigestDelivery.Status.FAILED,
            ],
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__lt=stale_before,
        )
        | Q(
            status=DigestDelivery.Status.PROCESSING,
            processing_started_at__isnull=True,
        )
    ).update(
        status=DigestDelivery.Status.ABANDONED,
        processing_started_at=None,
        last_error="Maximum delivery attempts reached.",
    )


@shared_task(
    bind=True,
    max_retries=MAX_RETRIES,
    default_retry_delay=60,
    time_limit=300,
)
def send_user_weekly_digest(self, user_id, period_start):
    """Send and independently retry one user's weekly digest."""

    try:
        period_start = date.fromisoformat(period_start)
    except (TypeError, ValueError):
        return {"status": "invalid_period"}

    cutoff = period_start + timedelta(
        days=RETRY_WINDOW_DAYS,
    )

    if timezone.localdate() >= cutoff:
        DigestDelivery.objects.filter(
            user_id=user_id,
            period_start=period_start,
            status__in=[
                DigestDelivery.Status.PENDING,
                DigestDelivery.Status.FAILED,
            ],
        ).update(
            status=DigestDelivery.Status.ABANDONED,
            processing_started_at=None,
            last_error="Retry window expired.",
        )
        return {"status": "retry_window_expired"}

    User = get_user_model()

    user = User.objects.filter(
        pk=user_id,
        is_active=True,
        receive_weekly_digest=True,
    ).exclude(
        email="",
    ).first()

    if user is None:
        return {"status": "user_ineligible"}

    delivery, _ = DigestDelivery.objects.get_or_create(
        user=user,
        period_start=period_start,
    )

    if delivery.status == DigestDelivery.Status.SENT:
        return {"status": "already_sent"}

    if delivery.status == DigestDelivery.Status.ABANDONED:
        return {"status": "abandoned"}

    if delivery.attempt_count >= MAX_ATTEMPTS:
        if delivery.status in [
            DigestDelivery.Status.PENDING,
            DigestDelivery.Status.FAILED,
        ]:
            delivery.status = DigestDelivery.Status.ABANDONED
            delivery.processing_started_at = None
            delivery.last_error = "Maximum delivery attempts reached."

            delivery.save(
                update_fields=[
                    "status",
                    "processing_started_at",
                    "last_error",
                ],
            )

        return {
            "status": delivery.status,
            "attempts": delivery.attempt_count,
        }

    if not claim_delivery(delivery):
        delivery.refresh_from_db()

        return {
            "status": delivery.status,
            "attempts": delivery.attempt_count,
        }

    delivery.refresh_from_db()

    try:
        movies = get_weekly_top_movies()

        if not movies:
            raise RuntimeError(
                "No reviewed movies are available for the digest."
            )

        unsubscribe_token = make_digest_unsubscribe_token(user)

        unsubscribe_url = (
            f"{settings.SITE_URL}"
            f"{reverse('accounts:digest_unsubscribe', kwargs={'token': unsubscribe_token})}"
        )

        context = {
            "user": user,
            "movies": movies,
            "unsubscribe_url": unsubscribe_url,
        }

        subject = "Your Weekly Top-Rated Movies Digest"

        text_content = render_to_string(
            "digests/weekly_top_movies.txt",
            context,
        )

        html_content = render_to_string(
            "digests/weekly_top_movies.html",
            context,
        )

        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )

        email.attach_alternative(
            html_content,
            "text/html",
        )

        result = email.send(fail_silently=False)

        if result != 1:
            raise RuntimeError(
                "Email backend did not confirm successful delivery."
            )

    except Exception as exc:
        delivery.status = DigestDelivery.Status.FAILED
        delivery.processing_started_at = None
        delivery.last_error = str(exc)

        if (
            delivery.attempt_count >= MAX_ATTEMPTS
            or timezone.localdate() >= cutoff
        ):
            if timezone.localdate() >= cutoff:
                delivery.status = DigestDelivery.Status.ABANDONED
                delivery.last_error = "Retry window expired."
            else:
                delivery.status = DigestDelivery.Status.ABANDONED
                delivery.last_error = (
                    "Maximum delivery attempts reached. "
                    f"Last error: {exc}"
                )

            delivery.save(
                update_fields=[
                    "status",
                    "processing_started_at",
                    "last_error",
                ],
            )

            return {
                "status": delivery.status,
                "attempts": delivery.attempt_count,
            }

        delivery.save(
            update_fields=[
                "status",
                "processing_started_at",
                "last_error",
            ],
        )

        countdown = 60 * (2 ** self.request.retries)

        raise self.retry(
            exc=exc,
            countdown=countdown,
        )

    delivery.status = DigestDelivery.Status.SENT
    delivery.processing_started_at = None
    delivery.sent_at = timezone.now()
    delivery.last_error = ""

    delivery.save(
        update_fields=[
            "status",
            "processing_started_at",
            "sent_at",
            "last_error",
        ],
    )

    return {
        "status": "sent",
        "attempts": delivery.attempt_count,
        "movie_count": len(movies),
    }


@shared_task
def send_weekly_top_movies_digest():
    """Schedule independent delivery tasks for eligible users."""

    exhausted_count = abandon_exhausted_deliveries()
    expired_count = abandon_expired_deliveries()
    abandoned_count = exhausted_count + expired_count

    movies = get_weekly_top_movies()

    if not movies:
        return {
            "scheduled": 0,
            "skipped": 0,
            "abandoned": abandoned_count,
            "reason": "No reviewed movies available.",
        }

    User = get_user_model()
    period_start = get_period_start()

    users = User.objects.filter(
        is_active=True,
        receive_weekly_digest=True,
    ).exclude(
        email="",
    ).only(
        "id",
    )

    scheduled_count = 0
    skipped_count = 0

    stale_before = timezone.now() - timedelta(
        minutes=PROCESSING_TIMEOUT_MINUTES,
    )

    for user in users:
        delivery, _ = DigestDelivery.objects.get_or_create(
            user=user,
            period_start=period_start,
        )

        if delivery.status in [
            DigestDelivery.Status.SENT,
            DigestDelivery.Status.ABANDONED,
            DigestDelivery.Status.FAILED,
        ]:
            skipped_count += 1
            continue

        if delivery.status == DigestDelivery.Status.PROCESSING:
            is_stale = (
                delivery.processing_started_at is None
                or delivery.processing_started_at < stale_before
            )

            if not is_stale:
                skipped_count += 1
                continue

        if delivery.attempt_count >= MAX_ATTEMPTS:
            skipped_count += 1
            continue

        send_user_weekly_digest.delay(
            user.pk,
            period_start.isoformat(),
        )

        scheduled_count += 1

    return {
        "scheduled": scheduled_count,
        "skipped": skipped_count,
        "abandoned": abandoned_count,
        "movie_count": len(movies),
    }
