from django.db.models import Avg, Count

from movies.models import Movie


DIGEST_MOVIE_LIMIT = 5


def get_weekly_top_movies():
    """Return the five highest-rated movies with user reviews."""

    return list(
        Movie.objects.annotate(
            average_rating=Avg("reviews__rating"),
            review_count=Count("reviews"),
        )
        .filter(review_count__gte=1)
        .prefetch_related("genres")
        .order_by(
            "-average_rating",
            "-review_count",
            "-tmdb_vote_average",
            "title",
        )[:DIGEST_MOVIE_LIMIT]
    )