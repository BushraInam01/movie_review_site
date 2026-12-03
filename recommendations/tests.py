from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import CustomUser
from movies.models import Movie
from recommendations.services import (
    calculate_pearson_similarity,
    get_recommendations_for_user,
)
from reviews.models import Review
from watchlist.models import WatchlistItem


class PearsonSimilarityTests(TestCase):

    def test_identical_rating_patterns_return_one(self):
        self.assertAlmostEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 4, 3: 2},
                {1: 5, 2: 4, 3: 2},
            ),
            1.0,
        )

    def test_opposite_rating_patterns_return_negative_one(self):
        self.assertAlmostEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 3, 3: 1},
                {1: 1, 2: 3, 3: 5},
            ),
            -1.0,
        )

    def test_unrelated_rating_patterns_return_zero(self):
        self.assertAlmostEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 3, 3: 1, 4: 3},
                {1: 3, 2: 5, 3: 3, 4: 1},
            ),
            0.0,
        )

    def test_insufficient_common_movies_return_zero(self):
        self.assertEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 4},
                {1: 5, 3: 3},
            ),
            0.0,
        )

    def test_no_common_movies_return_zero(self):
        self.assertEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 4},
                {3: 5, 4: 3},
            ),
            0.0,
        )

    def test_constant_ratings_return_zero(self):
        self.assertEqual(
            calculate_pearson_similarity(
                {1: 5, 2: 5, 3: 5},
                {1: 4, 2: 4, 3: 4},
            ),
            0.0,
        )

    def test_similarity_is_symmetric(self):
        user_a = {1: 5, 2: 4, 3: 2}
        user_b = {1: 4, 2: 3, 3: 1}

        self.assertAlmostEqual(
            calculate_pearson_similarity(user_a, user_b),
            calculate_pearson_similarity(user_b, user_a),
        )


class RecommendationServiceTests(TestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="user@example.com",
            full_name="Main User",
            password="TestPassword123!",
        )

        self.similar_user = CustomUser.objects.create_user(
            email="similar@example.com",
            full_name="Similar User",
            password="TestPassword123!",
        )

        self.movie_1 = self.create_movie(101, "Movie One")
        self.movie_2 = self.create_movie(102, "Movie Two")
        self.movie_3 = self.create_movie(103, "Movie Three")
        self.movie_4 = self.create_movie(
            104,
            "Recommended Movie",
            vote_average="8.50",
        )

        self.create_review(self.user, self.movie_1, 5)
        self.create_review(self.user, self.movie_2, 3)
        self.create_review(self.user, self.movie_3, 1)

        self.create_review(self.similar_user, self.movie_1, 5)
        self.create_review(self.similar_user, self.movie_2, 3)
        self.create_review(self.similar_user, self.movie_3, 1)
        self.create_review(self.similar_user, self.movie_4, 5)

    @staticmethod
    def create_movie(tmdb_id, title, vote_average="0.00"):
        return Movie.objects.create(
            tmdb_id=tmdb_id,
            title=title,
            tmdb_vote_average=vote_average,
        )

    @staticmethod
    def create_review(user, movie, rating):
        return Review.objects.create(
            user=user,
            movie=movie,
            rating=rating,
            content="This is a useful movie review.",
        )

    def test_similar_user_movie_is_recommended(self):
        recommendations = get_recommendations_for_user(self.user)

        recommended_movies = [
            item["movie"]
            for item in recommendations
        ]

        self.assertIn(self.movie_4, recommended_movies)

    def test_recommendation_has_predicted_score(self):
        recommendations = get_recommendations_for_user(self.user)

        recommended_item = next(
            item
            for item in recommendations
            if item["movie"] == self.movie_4
        )

        self.assertEqual(recommended_item["score"], 5.0)
        self.assertTrue(recommended_item["is_personalized"])

    def test_already_reviewed_movies_are_excluded(self):
        recommendations = get_recommendations_for_user(self.user)

        recommended_movies = [
            item["movie"]
            for item in recommendations
        ]

        self.assertNotIn(self.movie_1, recommended_movies)
        self.assertNotIn(self.movie_2, recommended_movies)
        self.assertNotIn(self.movie_3, recommended_movies)

    def test_watchlist_movies_are_excluded(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie_4,
            status=WatchlistItem.Status.WATCHLIST,
        )

        recommendations = get_recommendations_for_user(self.user)

        recommended_movies = [
            item["movie"]
            for item in recommendations
        ]

        self.assertNotIn(self.movie_4, recommended_movies)

    def test_watched_movies_are_excluded(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie_4,
            status=WatchlistItem.Status.WATCHED,
            watched_at=timezone.now(),
        )

        recommendations = get_recommendations_for_user(self.user)

        recommended_movies = [
            item["movie"]
            for item in recommendations
        ]

        self.assertNotIn(self.movie_4, recommended_movies)

    def test_new_user_receives_popular_fallback(self):
        new_user = CustomUser.objects.create_user(
            email="new@example.com",
            full_name="New User",
            password="TestPassword123!",
        )

        recommendations = get_recommendations_for_user(new_user)

        self.assertTrue(recommendations)
        self.assertTrue(
            all(
                item["is_personalized"] is False
                for item in recommendations
            )
        )

    def test_fallback_excludes_watchlist_movies(self):
        new_user = CustomUser.objects.create_user(
            email="fallback@example.com",
            full_name="Fallback User",
            password="TestPassword123!",
        )

        WatchlistItem.objects.create(
            user=new_user,
            movie=self.movie_4,
            status=WatchlistItem.Status.WATCHLIST,
        )

        recommendations = get_recommendations_for_user(new_user)

        recommended_movies = [
            item["movie"]
            for item in recommendations
        ]

        self.assertNotIn(self.movie_4, recommended_movies)

    def test_insufficient_common_ratings_use_fallback(self):
        new_user = CustomUser.objects.create_user(
            email="limited@example.com",
            full_name="Limited User",
            password="TestPassword123!",
        )

        self.create_review(new_user, self.movie_1, 5)

        recommendations = get_recommendations_for_user(new_user)

        self.assertTrue(
            all(
                item["is_personalized"] is False
                for item in recommendations
            )
        )


class RecommendationPageTests(TestCase):

    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="pageuser@example.com",
            full_name="Page User",
            password="TestPassword123!",
        )

        self.similar_user = CustomUser.objects.create_user(
            email="similarpage@example.com",
            full_name="Similar Page User",
            password="TestPassword123!",
        )

        self.movie_1 = Movie.objects.create(
            tmdb_id=201,
            title="First Movie",
        )
        self.movie_2 = Movie.objects.create(
            tmdb_id=202,
            title="Second Movie",
        )
        self.movie_3 = Movie.objects.create(
            tmdb_id=203,
            title="Third Movie",
        )
        self.movie_4 = Movie.objects.create(
            tmdb_id=204,
            title="Personalized Movie",
            tmdb_vote_average="8.50",
        )

        self.create_review(self.user, self.movie_1, 5)
        self.create_review(self.user, self.movie_2, 3)
        self.create_review(self.user, self.movie_3, 1)

        self.create_review(self.similar_user, self.movie_1, 5)
        self.create_review(self.similar_user, self.movie_2, 3)
        self.create_review(self.similar_user, self.movie_3, 1)
        self.create_review(self.similar_user, self.movie_4, 5)

        self.url = reverse("recommendations:recommendation-list")

    @staticmethod
    def create_review(user, movie, rating):
        return Review.objects.create(
            user=user,
            movie=movie,
            rating=rating,
            content="This is a useful movie review.",
        )

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        expected_url = (
            f"{reverse('accounts:login')}?next={self.url}"
        )

        self.assertRedirects(
            response,
            expected_url,
            fetch_redirect_response=False,
        )

    def test_logged_in_user_can_access_recommendations_page(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "recommendations/recommendation_list.html",
        )

    def test_personalized_recommendations_are_displayed(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertTrue(
            response.context["has_personalized_recommendations"]
        )

        recommended_movies = [
            item["movie"]
            for item in response.context["recommendations"]
        ]

        self.assertIn(self.movie_4, recommended_movies)
        self.assertContains(response, "Personalized Recommendations")
        self.assertContains(response, "Personalized Movie")

    def test_authenticated_navbar_contains_recommendations_link(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            reverse("recommendations:recommendation-list"),
        )