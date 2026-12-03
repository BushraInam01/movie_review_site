from django.contrib import admin

from .models import WatchlistItem


@admin.register(WatchlistItem)
class WatchlistItemAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "movie",
        "status",
        "added_at",
        "watched_at",
    )
    list_filter = ("status", "added_at", "watched_at")
    search_fields = (
        "user__email",
        "movie__title",
    )
    readonly_fields = ("added_at",)
    list_select_related = ("user", "movie")
    ordering = ("-added_at",)