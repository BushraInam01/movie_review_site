from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import ListView

from movies.models import Movie
from .models import WatchlistItem


class WatchlistListView(LoginRequiredMixin, ListView):
    """Display the logged-in user's watchlist."""

    model = WatchlistItem
    template_name = "watchlist/watchlist_list.html"
    context_object_name = "watchlist_items"

    def get_queryset(self):
        return (
            WatchlistItem.objects
            .filter(
                user=self.request.user,
                status=WatchlistItem.Status.WATCHLIST,
            )
            .select_related("movie")
        )


class WatchedHistoryListView(LoginRequiredMixin, ListView):
    """Display the logged-in user's watched movie history."""

    model = WatchlistItem
    template_name = "watchlist/watched_history.html"
    context_object_name = "watched_items"

    def get_queryset(self):
        return (
            WatchlistItem.objects
            .filter(
                user=self.request.user,
                status=WatchlistItem.Status.WATCHED,
            )
            .select_related("movie")
        )


class AddToWatchlistView(LoginRequiredMixin, View):
    """Add a movie to the logged-in user's watchlist."""

    def post(self, request, movie_id):
        movie = get_object_or_404(Movie, pk=movie_id)

        item, created = WatchlistItem.objects.get_or_create(
            user=request.user,
            movie=movie,
            defaults={
                "status": WatchlistItem.Status.WATCHLIST,
            },
        )

        if created:
            messages.success(
                request,
                f'"{movie.title}" was added to your watchlist.',
            )
        elif item.status == WatchlistItem.Status.WATCHED:
            messages.info(
                request,
                f'"{movie.title}" is already in your watched history.',
            )
        else:
            messages.info(
                request,
                f'"{movie.title}" is already in your watchlist.',
            )

        return redirect(
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": movie.tmdb_id},
            )
        )


class MarkAsWatchedView(LoginRequiredMixin, View):
    """Move the user's watchlist item into watched history."""

    def post(self, request, pk):
        item = get_object_or_404(
            WatchlistItem,
            pk=pk,
            user=request.user,
            status=WatchlistItem.Status.WATCHLIST,
        )

        item.status = WatchlistItem.Status.WATCHED
        item.watched_at = timezone.now()
        item.save(update_fields=["status", "watched_at"])

        messages.success(
            request,
            f'"{item.movie.title}" marked as watched.',
        )

        return redirect("watchlist:watchlist-list")


class RemoveWatchlistItemView(LoginRequiredMixin, View):
    """Remove one of the logged-in user's own records."""

    def post(self, request, pk):
        item = get_object_or_404(
            WatchlistItem,
            pk=pk,
            user=request.user,
        )

        was_watched = item.status == WatchlistItem.Status.WATCHED
        movie_title = item.movie.title
        item.delete()

        messages.success(
            request,
            f'"{movie_title}" was removed.',
        )

        if was_watched:
            return redirect("watchlist:watched-history")

        return redirect("watchlist:watchlist-list")