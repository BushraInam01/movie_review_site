from django.conf import settings
from django.db import models
from django.db.models import Q


class WatchlistItem(models.Model):
    """Store a user's watchlist and watched movie history."""

    class Status(models.TextChoices):
        WATCHLIST = "watchlist", "Watchlist"
        WATCHED = "watched", "Watched"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="watchlist_items",
    )

    movie = models.ForeignKey(
        "movies.Movie",
        on_delete=models.CASCADE,
        related_name="user_watchlist_items",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.WATCHLIST,
    )

    added_at = models.DateTimeField(
        auto_now_add=True,
    )

    watched_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-added_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["user", "movie"],
                name="unique_user_movie_watchlist",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="watchlist", watched_at__isnull=True)
                    | Q(status="watched", watched_at__isnull=False)
                ),
                name="valid_watchlist_watched_date",
            ),
        ]

        indexes = [
            models.Index(
                fields=["user", "status"],
                name="watchlist_user_status_idx",
            ),
        ]

    def __str__(self):
        return f"{self.user} - {self.movie} ({self.get_status_display()})"