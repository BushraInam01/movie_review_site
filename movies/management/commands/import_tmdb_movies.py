from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.dateparse import parse_date

from movies.models import Genre, Movie
from movies.services.tmdb import TMDBAPIError, TMDBService


class Command(BaseCommand):
    help = "Import popular movies and their details from TMDB."

    def add_arguments(self, parser):
        parser.add_argument(
            "--pages",
            type=int,
            default=1,
            help="Number of popular movie pages to import.",
        )

    def handle(self, *args, **options):
        pages = options["pages"]

        if pages < 1:
            raise CommandError(
                "Pages must be at least 1."
            )

        try:
            service = TMDBService()
        except TMDBAPIError as exc:
            raise CommandError(str(exc)) from exc

        created_count = 0
        updated_count = 0
        skipped_count = 0

        for page in range(1, pages + 1):
            self.stdout.write(
                f"Fetching popular movies: page {page}"
            )

            try:
                response = service.get(
                    "movie/popular",
                    params={
                        "language": "en-US",
                        "page": page,
                    },
                )
            except TMDBAPIError as exc:
                raise CommandError(str(exc)) from exc

            results = response.get("results")

            if not isinstance(results, list):
                raise CommandError(
                    "TMDB returned an invalid movie list."
                )

            for item in results:
                if not isinstance(item, dict):
                    skipped_count += 1
                    continue

                tmdb_id = item.get("id")

                if not isinstance(tmdb_id, int) or tmdb_id <= 0:
                    skipped_count += 1
                    continue

                try:
                    details = service.get(
                        f"movie/{tmdb_id}",
                        params={"language": "en-US"},
                    )

                    if not isinstance(details, dict):
                        skipped_count += 1
                        continue

                    movie_data = self.prepare_movie_data(
                        details,
                        item,
                    )

                    genre_ids = [
                        genre["id"]
                        for genre in details.get("genres", [])
                        if isinstance(genre, dict)
                        and isinstance(genre.get("id"), int)
                    ]

                    with transaction.atomic():
                        movie, created = Movie.objects.update_or_create(
                            tmdb_id=tmdb_id,
                            defaults=movie_data,
                        )

                        movie.genres.set(
                            Genre.objects.filter(
                                tmdb_id__in=genre_ids
                            )
                        )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

                    self.stdout.write(
                        f"Processed: {movie.title}"
                    )

                except TMDBAPIError as exc:
                    raise CommandError(
                        f"Failed to import movie ID {tmdb_id}: {exc}"
                    ) from exc

                except (InvalidOperation, TypeError, ValueError) as exc:
                    raise CommandError(
                        f"Invalid data for movie ID {tmdb_id}: {exc}"
                    ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Movie import completed successfully. "
                f"Created: {created_count}, "
                f"Updated: {updated_count}, "
                f"Skipped: {skipped_count}"
            )
        )

    @staticmethod
    def prepare_movie_data(details, summary):
        """Convert TMDB movie data into Django model fields."""

        release_date = parse_date(
            details.get("release_date") or ""
        )

        runtime = details.get("runtime")

        if not isinstance(runtime, int) or runtime <= 0:
            runtime = None

        popularity = Decimal(
            str(details.get("popularity") or 0)
        ).quantize(Decimal("0.001"))

        vote_average = Decimal(
            str(details.get("vote_average") or 0)
        ).quantize(Decimal("0.01"))

        return {
            "title": (
                details.get("title")
                or summary.get("title")
                or "Untitled"
            ),
            "original_title": details.get("original_title") or "",
            "overview": details.get("overview") or "",
            "tagline": details.get("tagline") or "",
            "release_date": release_date,
            "runtime": runtime,
            "original_language": details.get("original_language") or "",
            "poster_path": details.get("poster_path") or "",
            "backdrop_path": details.get("backdrop_path") or "",
            "homepage": details.get("homepage") or "",
            "imdb_id": details.get("imdb_id") or "",
            "popularity": popularity,
            "tmdb_vote_average": vote_average,
            "tmdb_vote_count": max(
                int(details.get("vote_count") or 0),
                0,
            ),
            "adult": bool(details.get("adult", False)),
        }