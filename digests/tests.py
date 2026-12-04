from unittest.mock import patch

from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.test import TestCase, override_settings

from accounts.models import CustomUser
from digests.models import DigestDelivery
from digests.services import get_weekly_top_movies
from digests.tasks import send_weekly_top_movies_digest
from movies.models import Movie
from reviews.models import Review


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="test@moviereview.local",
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

    def test_digest_is_sent_only_to_active_opted_in_users(self):
        self.create_review(self.user1, self.movie1, 5)

        result = send_weekly_top_movies_digest()

        self.assertEqual(result["sent"], 2)
        self.assertEqual(result["movie_count"], 1)
        self.assertEqual(len(mail.outbox), 2)

        recipients = {
            email.to[0]
            for email in mail.outbox
        }

        self.assertEqual(
            recipients,
            {
                "user1@example.com",
                "user2@example.com",
            },
        )

        self.assertNotIn("inactive@example.com", recipients)
        self.assertNotIn("optedout@example.com", recipients)

    def test_digest_email_contains_movie_information_and_unsubscribe_link(self):
        self.create_review(self.user1, self.movie1, 5)

        send_weekly_top_movies_digest()

        email = mail.outbox[0]

        self.assertEqual(
            email.subject,
            "Your Weekly Top-Rated Movies Digest",
        )
        self.assertIn("Top Rated Movie", email.body)
        self.assertIn("5.0/5", email.body)
        self.assertIn("highest-rated movies", email.body)
        self.assertIn(
            "/accounts/digest/unsubscribe/",
            email.body,
        )
        self.assertEqual(len(email.alternatives), 1)

        html_content = email.alternatives[0][0]

        self.assertIn("Top Rated Movie", html_content)
        self.assertIn("Average rating", html_content)
        self.assertIn(
            "/accounts/digest/unsubscribe/",
            html_content,
        )
        self.assertIn("unsubscribe here", html_content)

    def test_successful_delivery_is_not_resent_on_rerun(self):
        self.create_review(self.user1, self.movie1, 5)

        first_result = send_weekly_top_movies_digest()

        self.assertEqual(first_result["sent"], 2)
        self.assertEqual(len(mail.outbox), 2)

        mail.outbox.clear()

        second_result = send_weekly_top_movies_digest()

        self.assertEqual(second_result["sent"], 0)
        self.assertEqual(second_result["skipped"], 2)
        self.assertEqual(len(mail.outbox), 0)

        self.assertEqual(
            DigestDelivery.objects.filter(
                status=DigestDelivery.Status.SENT,
            ).count(),
            2,
        )

    def test_failure_does_not_stop_other_users_and_failed_delivery_retries(self):
        self.create_review(self.user1, self.movie1, 5)

        original_send = EmailMultiAlternatives.send

        def send_with_one_failure(email, fail_silently=False):
            if email.to == ["user1@example.com"]:
                raise RuntimeError("Simulated SMTP failure")

            return original_send(
                email,
                fail_silently=fail_silently,
            )

        with patch(
            "digests.tasks.EmailMultiAlternatives.send",
            autospec=True,
            side_effect=send_with_one_failure,
        ):
            first_result = send_weekly_top_movies_digest()

        self.assertEqual(first_result["sent"], 1)
        self.assertEqual(first_result["failed"], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            ["user2@example.com"],
        )

        failed_delivery = DigestDelivery.objects.get(
            user=self.user1,
        )
        successful_delivery = DigestDelivery.objects.get(
            user=self.user2,
        )

        self.assertEqual(
            failed_delivery.status,
            DigestDelivery.Status.FAILED,
        )
        self.assertIn(
            "Simulated SMTP failure",
            failed_delivery.last_error,
        )
        self.assertEqual(failed_delivery.attempt_count, 1)

        self.assertEqual(
            successful_delivery.status,
            DigestDelivery.Status.SENT,
        )

        mail.outbox.clear()

        second_result = send_weekly_top_movies_digest()

        self.assertEqual(second_result["sent"], 1)
        self.assertEqual(second_result["failed"], 0)
        self.assertEqual(second_result["skipped"], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(
            mail.outbox[0].to,
            ["user1@example.com"],
        )

        failed_delivery.refresh_from_db()

        self.assertEqual(
            failed_delivery.status,
            DigestDelivery.Status.SENT,
        )
        self.assertEqual(failed_delivery.attempt_count, 2)
        self.assertIsNotNone(failed_delivery.sent_at)

    def test_zero_email_backend_result_is_counted_as_failure(self):
        self.create_review(self.user1, self.movie1, 5)

        with patch(
            "digests.tasks.EmailMultiAlternatives.send",
            autospec=True,
            return_value=0,
        ):
            result = send_weekly_top_movies_digest()

        self.assertEqual(result["sent"], 0)
        self.assertEqual(result["failed"], 2)
        self.assertEqual(len(mail.outbox), 0)

        self.assertEqual(
            DigestDelivery.objects.filter(
                status=DigestDelivery.Status.FAILED,
            ).count(),
            2,
        )

    def test_no_reviews_means_no_digest_emails(self):
        result = send_weekly_top_movies_digest()

        self.assertEqual(result["sent"], 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("reason", result)