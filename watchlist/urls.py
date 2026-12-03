from django.urls import path

from .views import (
    AddToWatchlistView,
    MarkAsWatchedView,
    RemoveWatchlistItemView,
    WatchedHistoryListView,
    WatchlistListView,
)

app_name = "watchlist"

urlpatterns = [
    path("", WatchlistListView.as_view(), name="watchlist-list"),
    path("history/", WatchedHistoryListView.as_view(), name="watched-history"),
    path("add/<int:movie_id>/", AddToWatchlistView.as_view(), name="add-to-watchlist"),
    path("mark-watched/<int:pk>/", MarkAsWatchedView.as_view(), name="mark-as-watched"),
    path("remove/<int:pk>/", RemoveWatchlistItemView.as_view(), name="remove-watchlist-item"),
]