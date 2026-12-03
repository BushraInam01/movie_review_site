from math import sqrt

from movies.models import Movie
from reviews.models import Review
from watchlist.models import WatchlistItem


MIN_COMMON_MOVIES = 2


def calculate_pearson_similarity(user_a_ratings, user_b_ratings):
    common_movies = set(user_a_ratings) & set(user_b_ratings)

    if len(common_movies) < MIN_COMMON_MOVIES:
        return 0.0

    ratings_a = [user_a_ratings[movie_id] for movie_id in common_movies]
    ratings_b = [user_b_ratings[movie_id] for movie_id in common_movies]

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
    all_reviews = Review.objects.values_list(
        "user_id",
        "movie_id",
        "rating",
    )

    ratings_by_user = {}

    for user_id, movie_id, rating in all_reviews:
        ratings_by_user.setdefault(user_id, {})[movie_id] = rating

    current_user_ratings = ratings_by_user.get(user.id, {})

    excluded_movie_ids = set(current_user_ratings)

    excluded_movie_ids.update(
        WatchlistItem.objects.filter(user=user).values_list(
            "movie_id",
            flat=True,
        )
    )

    if not current_user_ratings:
        return _get_popular_movies(excluded_movie_ids, limit)

    similarity_scores = {}

    for other_user_id, other_ratings in ratings_by_user.items():
        if other_user_id == user.id:
            continue

        similarity = calculate_pearson_similarity(
            current_user_ratings,
            other_ratings,
        )

        if similarity > 0:
            similarity_scores[other_user_id] = similarity

    if not similarity_scores:
        return _get_popular_movies(excluded_movie_ids, limit)

    weighted_scores = {}
    similarity_totals = {}

    for other_user_id, similarity in similarity_scores.items():
        other_ratings = ratings_by_user[other_user_id]

        for movie_id, rating in other_ratings.items():
            if movie_id in excluded_movie_ids:
                continue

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
            predicted_scores[movie_id] = weighted_total / total_similarity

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
    ).prefetch_related("genres").in_bulk()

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
        Movie.objects.exclude(pk__in=excluded_movie_ids)
        .prefetch_related("genres")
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