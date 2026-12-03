from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from movies.models import Movie
from .models import WatchlistItem


User = get_user_model()


class WatchlistItemModelTests(TestCase):
    """Test watchlist items, ownership, and database integrity."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="bushra@example.com",
            password="StrongPassword123!",
            full_name="Bushra Inam",
        )

        self.other_user = User.objects.create_user(
            email="arooj@example.com",
            password="StrongPassword123!",
            full_name="Arooj Fatima",
        )

        self.movie = Movie.objects.create(
            tmdb_id=550,
            title="Fight Club",
        )

    def test_create_watchlist_item(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.assertEqual(item.user, self.user)
        self.assertEqual(item.movie, self.movie)
        self.assertEqual(item.status, WatchlistItem.Status.WATCHLIST)
        self.assertIsNone(item.watched_at)
        self.assertIsNotNone(item.added_at)

    def test_watchlist_item_string_representation(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.assertEqual(
            str(item),
            "Bushra Inam - Fight Club (Watchlist)",
        )

    def test_user_can_have_multiple_movies(self):
        another_movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        WatchlistItem.objects.create(user=self.user, movie=self.movie)
        WatchlistItem.objects.create(user=self.user, movie=another_movie)

        self.assertEqual(
            WatchlistItem.objects.filter(user=self.user).count(),
            2,
        )

    def test_different_users_can_add_same_movie(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        other_item = WatchlistItem.objects.create(
            user=self.other_user,
            movie=self.movie,
        )

        self.assertEqual(
            WatchlistItem.objects.filter(movie=self.movie).count(),
            2,
        )
        self.assertEqual(other_item.user, self.other_user)

    def test_duplicate_movie_for_same_user_is_not_allowed(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WatchlistItem.objects.create(
                    user=self.user,
                    movie=self.movie,
                )

    def test_mark_movie_as_watched(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        watched_date = timezone.now()
        item.status = WatchlistItem.Status.WATCHED
        item.watched_at = watched_date
        item.save()

        item.refresh_from_db()

        self.assertEqual(item.status, WatchlistItem.Status.WATCHED)
        self.assertEqual(item.watched_at, watched_date)

    def test_watched_item_requires_watched_date(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WatchlistItem.objects.create(
                    user=self.user,
                    movie=self.movie,
                    status=WatchlistItem.Status.WATCHED,
                )

    def test_watchlist_item_cannot_have_watched_date(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WatchlistItem.objects.create(
                    user=self.user,
                    movie=self.movie,
                    status=WatchlistItem.Status.WATCHLIST,
                    watched_at=timezone.now(),
                )

    def test_invalid_status_and_date_combination_is_rejected(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                WatchlistItem.objects.create(
                    user=self.user,
                    movie=self.movie,
                    status="invalid",
                )

    def test_user_watchlist_reverse_relationship(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.assertIn(item, self.user.watchlist_items.all())

    def test_movie_watchlist_reverse_relationship(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.assertIn(item, self.movie.user_watchlist_items.all())

    def test_users_have_separate_watchlist_records(self):
        first_item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        second_movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        second_item = WatchlistItem.objects.create(
            user=self.other_user,
            movie=second_movie,
        )

        self.assertEqual(self.user.watchlist_items.count(), 1)
        self.assertEqual(self.other_user.watchlist_items.count(), 1)
        self.assertNotEqual(first_item.user, second_item.user)

    def test_deleting_user_deletes_watchlist_items(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.user.delete()

        self.assertEqual(
            WatchlistItem.objects.filter(movie=self.movie).count(),
            0,
        )

    def test_deleting_movie_deletes_watchlist_items(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.movie.delete()

        self.assertEqual(
            WatchlistItem.objects.filter(user=self.user).count(),
            0,
        )

    def test_default_ordering_is_newest_first(self):
        first_movie = Movie.objects.create(
            tmdb_id=1001,
            title="First Movie",
        )

        second_movie = Movie.objects.create(
            tmdb_id=1002,
            title="Second Movie",
        )

        first_item = WatchlistItem.objects.create(
            user=self.user,
            movie=first_movie,
        )

        second_item = WatchlistItem.objects.create(
            user=self.user,
            movie=second_movie,
        )

        later_time = timezone.now() + timedelta(seconds=1)

        WatchlistItem.objects.filter(pk=second_item.pk).update(
            added_at=later_time
        )

        items = list(WatchlistItem.objects.filter(user=self.user))

        self.assertEqual(items, [second_item, first_item])


class WatchlistViewTests(TestCase):
    """Test watchlist views, authentication, and user authorization."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="bushra@example.com",
            password="StrongPassword123!",
            full_name="Bushra Inam",
        )

        self.other_user = User.objects.create_user(
            email="arooj@example.com",
            password="StrongPassword123!",
            full_name="Arooj Fatima",
        )

        self.movie = Movie.objects.create(
            tmdb_id=550,
            title="Fight Club",
        )

        self.second_movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
        )

        self.watchlist_url = reverse("watchlist:watchlist-list")
        self.history_url = reverse("watchlist:watched-history")

    def test_anonymous_user_is_redirected_from_watchlist(self):
        response = self.client.get(self.watchlist_url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.watchlist_url}",
        )

    def test_anonymous_user_is_redirected_from_watched_history(self):
        response = self.client.get(self.history_url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.history_url}",
        )

    def test_user_only_sees_own_watchlist(self):
        own_item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        other_item = WatchlistItem.objects.create(
            user=self.other_user,
            movie=self.second_movie,
        )

        self.client.force_login(self.user)
        response = self.client.get(self.watchlist_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fight Club")
        self.assertNotContains(response, "Iron Man")
        self.assertEqual(
            list(response.context["watchlist_items"]),
            [own_item],
        )

    def test_user_only_sees_own_watched_history(self):
        own_item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
            status=WatchlistItem.Status.WATCHED,
            watched_at=timezone.now(),
        )

        WatchlistItem.objects.create(
            user=self.other_user,
            movie=self.second_movie,
            status=WatchlistItem.Status.WATCHED,
            watched_at=timezone.now(),
        )

        self.client.force_login(self.user)
        response = self.client.get(self.history_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fight Club")
        self.assertNotContains(response, "Iron Man")
        self.assertEqual(
            list(response.context["watched_items"]),
            [own_item],
        )

    def test_anonymous_user_cannot_add_movie(self):
        url = reverse(
            "watchlist:add-to-watchlist",
            kwargs={"movie_id": self.movie.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={url}",
        )
        self.assertFalse(
            WatchlistItem.objects.filter(movie=self.movie).exists()
        )

    def test_authenticated_user_can_add_movie(self):
        self.client.force_login(self.user)

        url = reverse(
            "watchlist:add-to-watchlist",
            kwargs={"movie_id": self.movie.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(
            response,
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": self.movie.tmdb_id},
            ),
        )

        item = WatchlistItem.objects.get(
            user=self.user,
            movie=self.movie,
        )

        self.assertEqual(item.status, WatchlistItem.Status.WATCHLIST)
        self.assertIsNone(item.watched_at)

    def test_adding_duplicate_movie_does_not_create_another_item(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:add-to-watchlist",
            kwargs={"movie_id": self.movie.pk},
        )

        self.client.post(url)

        self.assertEqual(
            WatchlistItem.objects.filter(
                user=self.user,
                movie=self.movie,
            ).count(),
            1,
        )

    def test_user_cannot_add_nonexistent_movie(self):
        self.client.force_login(self.user)

        url = reverse(
            "watchlist:add-to-watchlist",
            kwargs={"movie_id": 999999},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

    def test_mark_as_watched_updates_status_and_timestamp(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:mark-as-watched",
            kwargs={"pk": item.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(response, self.watchlist_url)

        item.refresh_from_db()

        self.assertEqual(item.status, WatchlistItem.Status.WATCHED)
        self.assertIsNotNone(item.watched_at)

    def test_user_cannot_mark_another_users_item_as_watched(self):
        item = WatchlistItem.objects.create(
            user=self.other_user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:mark-as-watched",
            kwargs={"pk": item.pk},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

        item.refresh_from_db()
        self.assertEqual(item.status, WatchlistItem.Status.WATCHLIST)
        self.assertIsNone(item.watched_at)

    def test_user_cannot_remove_another_users_item(self):
        item = WatchlistItem.objects.create(
            user=self.other_user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:remove-watchlist-item",
            kwargs={"pk": item.pk},
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(WatchlistItem.objects.filter(pk=item.pk).exists())

    def test_user_can_remove_own_watchlist_item(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:remove-watchlist-item",
            kwargs={"pk": item.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(response, self.watchlist_url)
        self.assertFalse(WatchlistItem.objects.filter(pk=item.pk).exists())

    def test_user_can_remove_own_watched_item(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
            status=WatchlistItem.Status.WATCHED,
            watched_at=timezone.now(),
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:remove-watchlist-item",
            kwargs={"pk": item.pk},
        )

        response = self.client.post(url)

        self.assertRedirects(response, self.history_url)
        self.assertFalse(WatchlistItem.objects.filter(pk=item.pk).exists())

    def test_add_view_rejects_get_request(self):
        self.client.force_login(self.user)

        url = reverse(
            "watchlist:add-to-watchlist",
            kwargs={"movie_id": self.movie.pk},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)

    def test_mark_watched_view_rejects_get_request(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:mark-as-watched",
            kwargs={"pk": item.pk},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)

    def test_remove_view_rejects_get_request(self):
        item = WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "watchlist:remove-watchlist-item",
            kwargs={"pk": item.pk},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 405)

    def test_movie_detail_shows_add_button_for_authenticated_user(self):
        self.client.force_login(self.user)

        url = reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add to Watchlist")

    def test_movie_detail_shows_existing_watchlist_status(self):
        WatchlistItem.objects.create(
            user=self.user,
            movie=self.movie,
        )

        self.client.force_login(self.user)

        url = reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

        response = self.client.get(url)

        self.assertContains(response, "already in your watchlist")
        self.assertNotContains(response, "Add to Watchlist")

    def test_movie_detail_shows_login_prompt_for_anonymous_user(self):
        url = reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Login to Continue")