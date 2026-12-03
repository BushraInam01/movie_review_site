from django.core import mail
from django.test import TestCase, override_settings

from accounts.models import CustomUser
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

    def test_digest_is_sent_to_active_users(self):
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

        self.assertNotIn(
            "inactive@example.com",
            recipients,
        )

    def test_digest_email_contains_movie_information(self):
        self.create_review(self.user1, self.movie1, 5)

        send_weekly_top_movies_digest()

        email = mail.outbox[0]

        self.assertEqual(
            email.subject,
            "Your Weekly Top Movies",
        )
        self.assertIn("Top Rated Movie", email.body)
        self.assertIn("5.0/5", email.body)
        self.assertEqual(len(email.alternatives), 1)

        html_content = email.alternatives[0][0]

        self.assertIn("Top Rated Movie", html_content)
        self.assertIn("Average rating", html_content)

    def test_no_reviews_means_no_digest_emails(self):
        result = send_weekly_top_movies_digest()

        self.assertEqual(result["sent"], 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIn("reason", result)