from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from movies.models import Movie
from .forms import ReviewForm
from .models import Review


class ReviewModelTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="reviewer@example.com",
            full_name="Test Reviewer",
            password="TestPassword123!",
        )

        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
            release_date=date(2008, 4, 30),
        )

    def test_create_review(self):
        review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie with a great story.",
        )

        self.assertEqual(review.rating, 5)
        self.assertEqual(review.movie, self.movie)
        self.assertEqual(review.user, self.user)

    def test_review_string_representation(self):
        review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=4,
            content="A very good movie overall.",
        )

        self.assertEqual(
            str(review),
            "Test Reviewer - Iron Man (4/5)",
        )

    def test_duplicate_user_movie_review_is_not_allowed(self):
        Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Review.objects.create(
                    user=self.user,
                    movie=self.movie,
                    rating=4,
                    content="Another review.",
                )

    def test_different_users_can_review_same_movie(self):
        another_user = CustomUser.objects.create_user(
            email="another@example.com",
            full_name="Another Reviewer",
            password="TestPassword123!",
        )

        Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        Review.objects.create(
            user=another_user,
            movie=self.movie,
            rating=4,
            content="Very good movie.",
        )

        self.assertEqual(self.movie.reviews.count(), 2)

    def test_rating_must_be_between_one_and_five(self):
        for invalid_rating in (0, 6):
            with self.subTest(rating=invalid_rating):
                with self.assertRaises(IntegrityError):
                    with transaction.atomic():
                        Review.objects.create(
                            user=self.user,
                            movie=self.movie,
                            rating=invalid_rating,
                            content="This is a test review.",
                        )

    def test_movie_deletion_also_deletes_reviews(self):
        Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        self.movie.delete()

        self.assertEqual(Review.objects.count(), 0)


class ReviewFormTests(TestCase):
    def test_valid_review_form(self):
        form = ReviewForm(
            data={
                "rating": 5,
                "content": "This is an excellent movie.",
            }
        )

        self.assertTrue(form.is_valid())

    def test_review_content_is_trimmed(self):
        form = ReviewForm(
            data={
                "rating": 4,
                "content": "  This movie is very good.  ",
            }
        )

        self.assertTrue(form.is_valid())
        self.assertEqual(
            form.cleaned_data["content"],
            "This movie is very good.",
        )

    def test_review_content_requires_ten_characters(self):
        form = ReviewForm(
            data={
                "rating": 5,
                "content": "Too short",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("content", form.errors)

    def test_review_content_cannot_be_blank(self):
        form = ReviewForm(
            data={
                "rating": 5,
                "content": "",
            }
        )

        self.assertFalse(form.is_valid())

    def test_review_content_maximum_length(self):
        form = ReviewForm(
            data={
                "rating": 5,
                "content": "A" * 2001,
            }
        )

        self.assertFalse(form.is_valid())

    def test_rating_must_be_between_one_and_five(self):
        for rating in (0, 6):
            with self.subTest(rating=rating):
                form = ReviewForm(
                    data={
                        "rating": rating,
                        "content": "This is a valid review.",
                    }
                )

                self.assertFalse(form.is_valid())


class ReviewCreateViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="reviewer@example.com",
            full_name="Test Reviewer",
            password="TestPassword123!",
        )

        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        self.url = reverse(
            "reviews:review-create",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

    def test_anonymous_user_cannot_create_review(self):
        response = self.client.post(
            self.url,
            {
                "rating": 5,
                "content": "Excellent movie.",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)
        self.assertEqual(Review.objects.count(), 0)

    def test_authenticated_user_can_create_review(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                "rating": 5,
                "content": "Excellent movie with a great story.",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": self.movie.tmdb_id},
            ),
        )

        review = Review.objects.get(
            user=self.user,
            movie=self.movie,
        )

        self.assertEqual(review.rating, 5)

    def test_review_is_assigned_to_logged_in_user(self):
        self.client.force_login(self.user)

        self.client.post(
            self.url,
            {
                "rating": 4,
                "content": "A very good movie overall.",
            },
        )

        review = Review.objects.get(movie=self.movie)

        self.assertEqual(review.user, self.user)

    def test_duplicate_review_redirects_to_edit_page(self):
        self.client.force_login(self.user)

        existing_review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            reverse(
                "reviews:review-update",
                kwargs={"pk": existing_review.pk},
            ),
        )

        self.assertEqual(Review.objects.count(), 1)

    def test_invalid_review_is_not_saved(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                "rating": 5,
                "content": "Short",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("content", response.context["form"].errors)
        self.assertEqual(Review.objects.count(), 0)

    def test_nonexistent_movie_returns_404(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "reviews:review-create",
                kwargs={"tmdb_id": 999999},
            )
        )

        self.assertEqual(response.status_code, 404)


class ReviewUpdateViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="owner@example.com",
            full_name="Review Owner",
            password="TestPassword123!",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="TestPassword123!",
        )

        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        self.review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=4,
            content="A very good movie.",
        )

        self.url = reverse(
            "reviews:review-update",
            kwargs={"pk": self.review.pk},
        )

    def test_owner_can_view_edit_form(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Edit Your Review")

    def test_owner_can_update_review(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                "rating": 5,
                "content": "An absolutely excellent movie.",
            },
        )

        self.assertRedirects(
            response,
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": self.movie.tmdb_id},
            ),
        )

        self.review.refresh_from_db()

        self.assertEqual(self.review.rating, 5)
        self.assertEqual(
            self.review.content,
            "An absolutely excellent movie.",
        )

    def test_other_user_cannot_update_review(self):
        self.client.force_login(self.other_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

        self.review.refresh_from_db()
        self.assertEqual(self.review.rating, 4)

    def test_anonymous_user_cannot_update_review(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)


class ReviewDeleteViewTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="owner@example.com",
            full_name="Review Owner",
            password="TestPassword123!",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            password="TestPassword123!",
        )

        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        self.review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        self.url = reverse(
            "reviews:review-delete",
            kwargs={"pk": self.review.pk},
        )

    def test_owner_can_view_delete_confirmation(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Delete Your Review?")

        self.assertTrue(
            Review.objects.filter(pk=self.review.pk).exists()
        )

    def test_owner_can_delete_review(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": self.movie.tmdb_id},
            ),
        )

        self.assertFalse(
            Review.objects.filter(pk=self.review.pk).exists()
        )

    def test_other_user_cannot_delete_review(self):
        self.client.force_login(self.other_user)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            Review.objects.filter(pk=self.review.pk).exists()
        )

    def test_anonymous_user_cannot_delete_review(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

        self.assertTrue(
            Review.objects.filter(pk=self.review.pk).exists()
        )


class MovieReviewIntegrationTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            email="reviewer@example.com",
            full_name="Test Reviewer",
            password="TestPassword123!",
        )

        self.other_user = CustomUser.objects.create_user(
            email="other@example.com",
            full_name="Another Reviewer",
            password="TestPassword123!",
        )

        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
            tmdb_vote_average=Decimal("7.67"),
        )

        self.url = reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

    def test_movie_detail_displays_reviews(self):
        Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "User Reviews")
        self.assertContains(response, "Excellent movie.")
        self.assertContains(response, "5.0")

    def test_movie_detail_displays_average_rating(self):
        Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        Review.objects.create(
            user=self.other_user,
            movie=self.movie,
            rating=3,
            content="A good movie.",
        )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["review_summary"]["average_rating"],
            4.0,
        )
        self.assertEqual(response.context["review_count"], 2)

    def test_logged_in_user_can_see_own_review(self):
        review = Review.objects.create(
            user=self.user,
            movie=self.movie,
            rating=5,
            content="Excellent movie.",
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["user_review"], review)
        self.assertContains(response, "Edit Your Review")

    def test_user_cannot_see_another_users_review_as_own(self):
        Review.objects.create(
            user=self.other_user,
            movie=self.movie,
            rating=4,
            content="A good movie.",
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context["user_review"])
        self.assertContains(response, "Write a Review")


    def test_movie_detail_paginates_reviews(self):
        for index in range(11):
            user = CustomUser.objects.create_user(
                email=f"pagination{index}@example.com",
                full_name=f"Reviewer {index}",
                password="TestPassword123!",
            )

            Review.objects.create(
                user=user,
                movie=self.movie,
                rating=5,
                content=f"Review number {index}.",
            )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["movie_reviews"]), 10)
        self.assertTrue(response.context["movie_reviews"].has_next())

    def test_movie_detail_second_review_page(self):
        for index in range(11):
            user = CustomUser.objects.create_user(
                email=f"page{index}@example.com",
                full_name=f"Reviewer {index}",
                password="TestPassword123!",
            )

            Review.objects.create(
                user=user,
                movie=self.movie,
                rating=5,
                content=f"Review number {index}.",
            )

        response = self.client.get(self.url, {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["movie_reviews"]), 1)
        self.assertFalse(response.context["movie_reviews"].has_next())

    def test_review_summary_and_count_include_all_pages(self):
        for index in range(11):
            user = CustomUser.objects.create_user(
                email=f"summary{index}@example.com",
                full_name=f"Reviewer {index}",
                password="TestPassword123!",
            )

            Review.objects.create(
                user=user,
                movie=self.movie,
                rating=5 if index < 10 else 3,
                content=f"Review number {index}.",
            )

        response = self.client.get(self.url, {"page": 2})

        self.assertEqual(
            response.context["review_summary"]["average_rating"],
            53 / 11,
        )
        self.assertEqual(response.context["review_count"], 11)
