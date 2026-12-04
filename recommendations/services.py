from math import sqrt

from movies.models import Movie
from reviews.models import Review
from watchlist.models import WatchlistItem


MIN_COMMON_MOVIES = 2


def calculate_pearson_similarity(user_a_ratings, user_b_ratings):
    common_movies = set(user_a_ratings) & set(user_b_ratings)

    if len(common_movies) < MIN_COMMON_MOVIES:
        return 0.0

    ratings_a = [
        user_a_ratings[movie_id]
        for movie_id in common_movies
    ]
    ratings_b = [
        user_b_ratings[movie_id]
        for movie_id in common_movies
    ]

    mean_a = sum(ratings_a) / len(ratings_a)
    mean_b = sum(ratings_b) / len(ratings_b)

    numerator = sum(
        (user_a_ratings[movie_id] - mean_a)
        * (user_b_ratings[movie_id] - mean_b)
        for movie_id in common_movies
    )

    denominator_a = sum(
        (user_a_ratings[movie_id] - mean_a) ** 2
        for movie_id in common_movies
    )

    denominator_b = sum(
        (user_b_ratings[movie_id] - mean_b) ** 2
        for movie_id in common_movies
    )

    denominator = sqrt(denominator_a * denominator_b)

    if denominator == 0:
        return 0.0

    return numerator / denominator


def get_recommendations_for_user(user, limit=12):
    """
    Generate personalized recommendations using collaborative filtering.

    Only reviews relevant to the current user's ratings and positively
    similar users are retrieved instead of loading the complete review
    table for every recommendation request.
    """

    current_user_reviews = Review.objects.filter(
        user=user,
    ).values_list(
        "movie_id",
        "rating",
    )

    current_user_ratings = {
        movie_id: rating
        for movie_id, rating in current_user_reviews
    }

    excluded_movie_ids = set(current_user_ratings)

    excluded_movie_ids.update(
        WatchlistItem.objects.filter(
            user=user,
        ).values_list(
            "movie_id",
            flat=True,
        )
    )

    if not current_user_ratings:
        return _get_popular_movies(excluded_movie_ids, limit)

    # First find users who reviewed movies also reviewed by this user.
    shared_reviews = Review.objects.filter(
        movie_id__in=current_user_ratings.keys(),
    ).exclude(
        user=user,
    ).values_list(
        "user_id",
        "movie_id",
        "rating",
    )

    shared_ratings_by_user = {}

    for user_id, movie_id, rating in shared_reviews:
        shared_ratings_by_user.setdefault(
            user_id,
            {},
        )[movie_id] = rating

    similarity_scores = {}

    for other_user_id, other_ratings in shared_ratings_by_user.items():
        similarity = calculate_pearson_similarity(
            current_user_ratings,
            other_ratings,
        )

        if similarity > 0:
            similarity_scores[other_user_id] = similarity

    if not similarity_scores:
        return _get_popular_movies(excluded_movie_ids, limit)

    # Fetch candidate ratings only from positively similar users.
    candidate_reviews = Review.objects.filter(
        user_id__in=similarity_scores.keys(),
    ).exclude(
        movie_id__in=excluded_movie_ids,
    ).values_list(
        "user_id",
        "movie_id",
        "rating",
    )

    weighted_scores = {}
    similarity_totals = {}

    for user_id, movie_id, rating in candidate_reviews:
        similarity = similarity_scores[user_id]

        weighted_scores[movie_id] = (
            weighted_scores.get(movie_id, 0)
            + similarity * rating
        )

        similarity_totals[movie_id] = (
            similarity_totals.get(movie_id, 0)
            + similarity
        )

    predicted_scores = {}

    for movie_id, weighted_total in weighted_scores.items():
        total_similarity = similarity_totals[movie_id]

        if total_similarity > 0:
            predicted_scores[movie_id] = (
                weighted_total / total_similarity
            )

    if not predicted_scores:
        return _get_popular_movies(excluded_movie_ids, limit)

    ranked_movie_ids = sorted(
        predicted_scores,
        key=predicted_scores.get,
        reverse=True,
    )[:limit]

    # Review.movie_id is Movie's primary key, not its TMDB ID.
    movies_by_id = Movie.objects.filter(
        pk__in=ranked_movie_ids,
    ).prefetch_related(
        "genres",
    ).in_bulk()

    recommendations = []

    for movie_id in ranked_movie_ids:
        movie = movies_by_id.get(movie_id)

        if movie is None:
            continue

        recommendations.append({
            "movie": movie,
            "score": round(predicted_scores[movie_id], 2),
            "is_personalized": True,
        })

    return recommendations


def _get_popular_movies(excluded_movie_ids, limit):
    movies = (
        Movie.objects.exclude(
            pk__in=excluded_movie_ids,
        )
        .prefetch_related(
            "genres",
        )
        .order_by(
            "-tmdb_vote_average",
            "-popularity",
            "title",
        )[:limit]
    )

    return [
        {
            "movie": movie,
            "score": movie.tmdb_vote_average,
            "is_personalized": False,
        }
        for movie in movies
    ]