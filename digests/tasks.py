from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from digests.models import DigestDelivery
from digests.services import get_weekly_top_movies
from accounts.tokens import make_digest_unsubscribe_token


@shared_task
def send_weekly_top_movies_digest():
    """Send the weekly digest and track each user's delivery."""

    User = get_user_model()
    movies = get_weekly_top_movies()

    if not movies:
        return {
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "reason": "No reviewed movies available.",
        }

    today = timezone.localdate()
    period_start = today - timedelta(days=today.weekday())

    users = User.objects.filter(
        is_active=True,
        receive_weekly_digest=True,
    ).exclude(
        email="",
    ).only(
        "id",
        "email",
        "full_name",
    )

    sent_count = 0
    failed_count = 0
    skipped_count = 0

    for user in users:
        delivery, _ = DigestDelivery.objects.get_or_create(
            user=user,
            period_start=period_start,
        )

        if delivery.status == DigestDelivery.Status.SENT:
            skipped_count += 1
            continue

        delivery.attempt_count += 1
        delivery.status = DigestDelivery.Status.PENDING
        delivery.last_error = ""
        delivery.save(
            update_fields=[
                "attempt_count",
                "status",
                "last_error",
            ],
        )

        try:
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
            delivery.last_error = str(exc)
            delivery.save(
                update_fields=[
                    "status",
                    "last_error",
                ],
            )

            failed_count += 1
            continue

        delivery.status = DigestDelivery.Status.SENT
        delivery.sent_at = timezone.now()
        delivery.last_error = ""
        delivery.save(
            update_fields=[
                "status",
                "sent_at",
                "last_error",
            ],
        )

        sent_count += 1

    return {
        "sent": sent_count,
        "failed": failed_count,
        "skipped": skipped_count,
        "movie_count": len(movies),
    }