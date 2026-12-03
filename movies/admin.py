from django.contrib import admin
from .models import Genre, Movie, MovieCredit, Person

class MovieCreditInline(admin.TabularInline):
    """Manage cast and crew directly from a movie."""

    model = MovieCredit
    extra = 0
    autocomplete_fields = ("person",)
    fields = (
        "person",
        "credit_type",
        "character_name",
        "job",
        "department",
        "display_order",
    )


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "tmdb_id",
    )

    search_fields = (
        "name",
        "tmdb_id",
    )

    ordering = ("name",)


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "known_for_department",
        "tmdb_id",
    )

    search_fields = (
        "name",
        "tmdb_id",
    )

    list_filter = (
        "known_for_department",
    )

    ordering = ("name",)


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "tmdb_id",
        "release_date",
        "tmdb_vote_average",
        "tmdb_vote_count",
        "popularity",
    )

    search_fields = (
        "title",
        "original_title",
        "tmdb_id",
        "imdb_id",
    )

    list_filter = (
        "adult",
        "original_language",
        "release_date",
        "genres",
    )

    filter_horizontal = (
        "genres",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    inlines = (
        MovieCreditInline,
    )

    ordering = (
        "-popularity",
        "title",
    )

    fieldsets = (
        (
            "Movie Information",
            {
                "fields": (
                    "tmdb_id",
                    "title",
                    "original_title",
                    "overview",
                    "tagline",
                    "release_date",
                    "runtime",
                ),
            },
        ),
        (
            "Media and External Links",
            {
                "fields": (
                    "poster_path",
                    "backdrop_path",
                    "homepage",
                    "imdb_id",
                ),
            },
        ),
        (
            "TMDB Information",
            {
                "fields": (
                    "original_language",
                    "popularity",
                    "tmdb_vote_average",
                    "tmdb_vote_count",
                    "adult",
                ),
            },
        ),
        (
            "Genres",
            {
                "fields": ("genres",),
            },
        ),
        (
            "Timestamps",
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )