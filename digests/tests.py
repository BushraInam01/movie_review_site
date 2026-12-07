from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
import time
from unittest.mock import patch

from celery.exceptions import Retry
from django.core import mail
from django.db import (
    OperationalError,
    close_old_connections,
    connections,
)
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import CustomUser
from digests.models import DigestDelivery
from digests.services import get_weekly_top_movies
from digests.tasks import (
    MAX_ATTEMPTS,
    PROCESSING_TIMEOUT_MINUTES,
    abandon_expired_deliveries,
    abandon_exhausted_deliveries,
    claim_delivery,
    get_period_start,
    send_user_weekly_digest,
    send_weekly_top_movies_digest,
)
from movies.models import Movie
from reviews.models import Review


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="test@moviereview.local",
    SITE_URL="https://movies.example.com",
)
class WeeklyDigestTests(TestCase):

    def setUp(self):
        self.user1 = CustomUser.objects.create_user(
            email="user1@example.com",
            full_name="User One",
            password="TestPassword123!",
        )

        self.user2 = CustomUser.objects.create_user(
            email="user2@example.com",
            full_name="User Two",
            password="TestPassword123!",
        )

        self.inactive_user = CustomUser.objects.create_user(
            email="inactive@example.com",
            full_name="Inactive User",
            password="TestPassword123!",
        )
        self.inactive_user.is_active = False
        self.inactive_user.save(update_fields=["is_active"])

        self.opted_out_user = CustomUser.objects.create_user(
            email="optedout@example.com",
            full_name="Opted Out User",
            password="TestPassword123!",
            receive_weekly_digest=False,
        )

        self.movie1 = Movie.objects.create(
            tmdb_id=900001,
            title="Top Rated Movie",
        )

        self.movie2 = Movie.objects.create(
            tmdb_id=900002,
            title="Second Movie",
        )

        self.unreviewed_movie = Movie.objects.create(
            tmdb_id=900003,
            title="Unreviewed Movie",
        )

    def create_review(self, user, movie, rating):
        return Review.objects.create(
            user=user,
            movie=movie,
            rating=rating,
            content="This is a useful movie review.",
        )

    def create_delivery(
        self,
        user=None,
        period_start=None,
        status=DigestDelivery.Status.PENDING,
        attempt_count=0,
        processing_started_at=None,
    ):
        return DigestDelivery.objects.create(
            user=user or self.user1,
            period_start=period_start or get_period_start(),
            status=status,
            attempt_count=attempt_count,
            processing_started_at=processing_started_at,
        )

    def schedule_current_digests(self):
        """Run the parent task and return scheduled user arguments."""

        with patch(
            "digests.tasks.send_user_weekly_digest.delay",
        ) as mocked_delay:
            result = send_weekly_top_movies_digest()

        return result, [
            call.args
            for call in mocked_delay.call_args_list
        ]

    def test_top_movies_are_ranked_by_average_rating(self):
        self.create_review(self.user1, self.movie1, 5)
        self.create_review(self.user2, self.movie1, 4)

        self.create_review(self.user1, self.movie2, 3)
        self.create_review(self.user2, self.movie2, 4)

        movies = get_weekly_top_movies()

        self.assertEqual(len(movies), 2)
        self.assertEqual(movies[0].pk, self.movie1.pk)
        self.assertEqual(movies[0].average_rating, 4.5)
        self.assertEqual(movies[0].review_count, 2)

    def test_unreviewed_movies_are_excluded(self):
        self.create_review(self.user1, self.movie1, 5)

        movies = get_weekly_top_movies()
        movie_ids = [movie.pk for movie in movies]

        self.assertIn(self.movie1.pk, movie_ids)
        self.assertNotIn(self.unreviewed_movie.pk, movie_ids)

    def test_parent_schedules_only_active_opted_in_users(self):
        self.create_review(self.user1, self.movie1, 5)

        result, scheduled = self.schedule_current_digests()

        self.assertEqual(result["scheduled"], 2)
        self.assertEqual(result["movie_count"], 1)
        self.assertEqual(len(scheduled), 2)

        scheduled_user_ids = {
            args[0]
            for args in scheduled
        }

        self.assertEqual(
            scheduled_user_ids,
            {self.user1.pk, self.user2.pk},
        )

        self.assertNotIn(
            self.inactive_user.pk,
            scheduled_user_ids,
        )
        self.assertNotIn(
            self.opted_out_user.pk,
            scheduled_user_ids,
        )

    def test_individual_digest_is_sent_successfully(self):
        self.create_review(self.user1, self.movie1, 5)

        period_start = get_period_start()

        result = send_user_weekly_digest.run(
            self.user1.pk,
            period_start.isoformat(),
        )

        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["movie_count"], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            ["user1@example.com"],
        )

        delivery = DigestDelivery.objects.get(
            user=self.user1,
            period_start=period_start,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.SENT,
        )
        self.assertIsNotNone(delivery.sent_at)
        self.assertIsNone(delivery.processing_started_at)

    def test_digest_email_contains_movie_and_unsubscribe_link(self):
        self.create_review(self.user1, self.movie1, 5)

        send_user_weekly_digest.run(
            self.user1.pk,
            get_period_start().isoformat(),
        )

        email = mail.outbox[0]

        self.assertEqual(
            email.subject,
            "Your Weekly Top-Rated Movies Digest",
        )
        self.assertIn("Top Rated Movie", email.body)
        self.assertIn("5.0/5", email.body)
        self.assertIn("highest-rated movies", email.body)
        self.assertIn(
            "https://movies.example.com/accounts/digest/unsubscribe/",
            email.body,
        )
        self.assertEqual(len(email.alternatives), 1)

        html_content = email.alternatives[0][0]

        self.assertIn("Top Rated Movie", html_content)
        self.assertIn("Average rating", html_content)
        self.assertIn(
            "https://movies.example.com/accounts/digest/unsubscribe/",
            html_content,
        )
        self.assertIn("unsubscribe here", html_content)

    def test_successful_delivery_is_not_resent(self):
        self.create_review(self.user1, self.movie1, 5)

        period_start = get_period_start()

        first_result = send_user_weekly_digest.run(
            self.user1.pk,
            period_start.isoformat(),
        )

        self.assertEqual(first_result["status"], "sent")
        self.assertEqual(len(mail.outbox), 1)

        mail.outbox.clear()

        second_result = send_user_weekly_digest.run(
            self.user1.pk,
            period_start.isoformat(),
        )

        self.assertEqual(second_result["status"], "already_sent")
        self.assertEqual(len(mail.outbox), 0)

        delivery = DigestDelivery.objects.get(
            user=self.user1,
            period_start=period_start,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.SENT,
        )
        self.assertEqual(delivery.attempt_count, 1)

    def test_failure_schedules_automatic_retry(self):
        self.create_review(self.user1, self.movie1, 5)

        with (
            patch(
                "digests.tasks.EmailMultiAlternatives.send",
                autospec=True,
                side_effect=RuntimeError("Simulated SMTP failure"),
            ),
            patch.object(
                send_user_weekly_digest,
                "retry",
                side_effect=Retry(),
            ) as mocked_retry,
        ):
            with self.assertRaises(Retry):
                send_user_weekly_digest.run(
                    self.user1.pk,
                    get_period_start().isoformat(),
                )

        mocked_retry.assert_called_once()

        retry_kwargs = mocked_retry.call_args.kwargs

        self.assertEqual(retry_kwargs["countdown"], 60)
        self.assertIsInstance(
            retry_kwargs["exc"],
            RuntimeError,
        )

        delivery = DigestDelivery.objects.get(
            user=self.user1,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.FAILED,
        )
        self.assertEqual(delivery.attempt_count, 1)
        self.assertIn(
            "Simulated SMTP failure",
            delivery.last_error,
        )
        self.assertIsNone(delivery.processing_started_at)

    def test_failed_delivery_can_succeed_on_next_attempt(self):
        self.create_review(self.user1, self.movie1, 5)

        period_start = get_period_start()

        with (
            patch(
                "digests.tasks.EmailMultiAlternatives.send",
                autospec=True,
                side_effect=RuntimeError("Temporary SMTP failure"),
            ),
            patch.object(
                send_user_weekly_digest,
                "retry",
                side_effect=Retry(),
            ),
        ):
            with self.assertRaises(Retry):
                send_user_weekly_digest.run(
                    self.user1.pk,
                    period_start.isoformat(),
                )

        mail.outbox.clear()

        result = send_user_weekly_digest.run(
            self.user1.pk,
            period_start.isoformat(),
        )

        self.assertEqual(result["status"], "sent")
        self.assertEqual(result["attempts"], 2)
        self.assertEqual(len(mail.outbox), 1)

        delivery = DigestDelivery.objects.get(
            user=self.user1,
            period_start=period_start,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.SENT,
        )
        self.assertEqual(delivery.attempt_count, 2)
        self.assertEqual(delivery.last_error, "")

    def test_maximum_attempts_are_enforced(self):
        self.create_review(self.user1, self.movie1, 5)

        delivery = self.create_delivery(
            status=DigestDelivery.Status.FAILED,
            attempt_count=MAX_ATTEMPTS,
        )

        result = send_user_weekly_digest.run(
            self.user1.pk,
            delivery.period_start.isoformat(),
        )

        self.assertEqual(
            result["status"],
            DigestDelivery.Status.ABANDONED,
        )
        self.assertEqual(result["attempts"], MAX_ATTEMPTS)
        self.assertEqual(len(mail.outbox), 0)

        delivery.refresh_from_db()

        self.assertEqual(delivery.attempt_count, MAX_ATTEMPTS)
        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.ABANDONED,
        )
        self.assertEqual(
            delivery.last_error,
            "Maximum delivery attempts reached.",
        )
        self.assertIsNone(delivery.processing_started_at)

    def test_exhausted_stale_processing_delivery_is_abandoned(self):
        old_processing_time = timezone.now() - timedelta(
            minutes=PROCESSING_TIMEOUT_MINUTES + 1,
        )

        delivery = self.create_delivery(
            status=DigestDelivery.Status.PROCESSING,
            attempt_count=MAX_ATTEMPTS,
            processing_started_at=old_processing_time,
        )

        abandoned_count = abandon_exhausted_deliveries()

        self.assertEqual(abandoned_count, 1)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.ABANDONED,
        )
        self.assertEqual(
            delivery.last_error,
            "Maximum delivery attempts reached.",
        )
        self.assertIsNone(delivery.processing_started_at)

    def test_fresh_exhausted_processing_delivery_is_not_abandoned(self):
        delivery = self.create_delivery(
            status=DigestDelivery.Status.PROCESSING,
            attempt_count=MAX_ATTEMPTS,
            processing_started_at=timezone.now(),
        )

        abandoned_count = abandon_exhausted_deliveries()

        self.assertEqual(abandoned_count, 0)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.PROCESSING,
        )
        self.assertEqual(delivery.attempt_count, MAX_ATTEMPTS)
        self.assertIsNotNone(delivery.processing_started_at)

    def test_zero_email_backend_result_schedules_retry(self):
        self.create_review(self.user1, self.movie1, 5)

        with (
            patch(
                "digests.tasks.EmailMultiAlternatives.send",
                autospec=True,
                return_value=0,
            ),
            patch.object(
                send_user_weekly_digest,
                "retry",
                side_effect=Retry(),
            ) as mocked_retry,
        ):
            with self.assertRaises(Retry):
                send_user_weekly_digest.run(
                    self.user1.pk,
                    get_period_start().isoformat(),
                )

        mocked_retry.assert_called_once()

        delivery = DigestDelivery.objects.get(
            user=self.user1,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.FAILED,
        )
        self.assertIn(
            "did not confirm successful delivery",
            delivery.last_error,
        )

    def test_atomic_claim_allows_only_one_worker(self):
        delivery = self.create_delivery()

        first_claim = claim_delivery(delivery)
        second_claim = claim_delivery(delivery)

        self.assertTrue(first_claim)
        self.assertFalse(second_claim)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.PROCESSING,
        )
        self.assertEqual(delivery.attempt_count, 1)
        self.assertIsNotNone(delivery.processing_started_at)

    def test_stale_processing_delivery_can_be_reclaimed(self):
        old_processing_time = timezone.now() - timedelta(
            minutes=PROCESSING_TIMEOUT_MINUTES + 1,
        )

        delivery = self.create_delivery(
            status=DigestDelivery.Status.PROCESSING,
            attempt_count=1,
            processing_started_at=old_processing_time,
        )

        claimed = claim_delivery(delivery)

        self.assertTrue(claimed)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.PROCESSING,
        )
        self.assertEqual(delivery.attempt_count, 2)
        self.assertGreater(
            delivery.processing_started_at,
            old_processing_time,
        )

    def test_expired_deliveries_are_abandoned(self):
        old_period = get_period_start() - timedelta(days=7)

        self.create_delivery(
            period_start=old_period,
            status=DigestDelivery.Status.FAILED,
            attempt_count=2,
        )

        with patch(
            "digests.tasks.timezone.localdate",
            return_value=old_period + timedelta(days=7),
        ):
            abandoned_count = abandon_expired_deliveries()

        self.assertEqual(abandoned_count, 1)

        delivery = DigestDelivery.objects.get(
            user=self.user1,
            period_start=old_period,
        )

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.ABANDONED,
        )
        self.assertEqual(
            delivery.last_error,
            "Retry window expired.",
        )
        self.assertIsNone(delivery.processing_started_at)

    def test_parent_task_abandons_old_deliveries(self):
        self.create_review(self.user1, self.movie1, 5)

        current_period = get_period_start()
        old_period = current_period - timedelta(days=7)

        old_delivery = self.create_delivery(
            period_start=old_period,
            status=DigestDelivery.Status.FAILED,
            attempt_count=2,
        )

        with (
            patch(
                "digests.tasks.timezone.localdate",
                return_value=current_period,
            ),
            patch(
                "digests.tasks.send_user_weekly_digest.delay",
            ),
        ):
            result = send_weekly_top_movies_digest()

        old_delivery.refresh_from_db()

        self.assertEqual(result["abandoned"], 1)
        self.assertEqual(
            old_delivery.status,
            DigestDelivery.Status.ABANDONED,
        )

    def test_expired_delivery_is_not_sent(self):
        self.create_review(self.user1, self.movie1, 5)

        period_start = get_period_start() - timedelta(days=7)

        delivery = self.create_delivery(
            period_start=period_start,
            status=DigestDelivery.Status.FAILED,
            attempt_count=1,
        )

        with patch(
            "digests.tasks.timezone.localdate",
            return_value=period_start + timedelta(days=7),
        ):
            result = send_user_weekly_digest.run(
                self.user1.pk,
                period_start.isoformat(),
            )

        self.assertEqual(
            result["status"],
            "retry_window_expired",
        )
        self.assertEqual(len(mail.outbox), 0)

        delivery.refresh_from_db()

        self.assertEqual(
            delivery.status,
            DigestDelivery.Status.ABANDONED,
        )

    def test_invalid_period_is_rejected(self):
        result = send_user_weekly_digest.run(
            self.user1.pk,
            "not-a-date",
        )

        self.assertEqual(
            result["status"],
            "invalid_period",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_ineligible_user_does_not_receive_digest(self):
        self.create_review(self.user1, self.movie1, 5)

        result = send_user_weekly_digest.run(
            self.opted_out_user.pk,
            get_period_start().isoformat(),
        )

        self.assertEqual(
            result["status"],
            "user_ineligible",
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_no_reviews_means_no_digest_tasks_are_scheduled(self):
        with patch(
            "digests.tasks.send_user_weekly_digest.delay",
        ) as mocked_delay:
            result = send_weekly_top_movies_digest()

        self.assertEqual(result["scheduled"], 0)
        self.assertEqual(result["skipped"], 0)
        self.assertIn("reason", result)
        mocked_delay.assert_not_called()


class ConcurrentDigestClaimTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="concurrent@example.com",
            full_name="Concurrent User",
            password="TestPassword123!",
        )

        self.delivery = DigestDelivery.objects.create(
            user=self.user,
            period_start=get_period_start(),
        )

    def claim_in_worker(self, barrier):
        close_old_connections()

        try:
            barrier.wait(timeout=10)

            for attempt in range(5):
                try:
                    delivery = DigestDelivery.objects.get(
                        pk=self.delivery.pk,
                    )
                    return claim_delivery(delivery)
                except OperationalError as exc:
                    if "locked" not in str(exc).lower() or attempt == 4:
                        raise

                    time.sleep(0.1 * (attempt + 1))
        finally:
            connections.close_all()

    def test_overlapping_workers_only_allow_one_claim(self):
        barrier = Barrier(2)

        with ThreadPoolExecutor(max_workers=2) as executor:
            first = executor.submit(
                self.claim_in_worker,
                barrier,
            )
            second = executor.submit(
                self.claim_in_worker,
                barrier,
            )

            results = [
                first.result(timeout=20),
                second.result(timeout=20),
            ]

        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 1)

        self.delivery.refresh_from_db()

        self.assertEqual(
            self.delivery.status,
            DigestDelivery.Status.PROCESSING,
        )
        self.assertEqual(self.delivery.attempt_count, 1)
        self.assertIsNotNone(
            self.delivery.processing_started_at,
        )
