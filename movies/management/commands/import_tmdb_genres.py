from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from movies.models import Genre
from movies.services.tmdb import TMDBAPIError, TMDBService


class Command(BaseCommand):
    help = "Import movie genres from the TMDB API."

    def handle(self, *args, **options):
        try:
            service = TMDBService()
            data = service.get(
                "genre/movie/list",
                params={"language": "en-US"},
            )
        except TMDBAPIError as exc:
            raise CommandError(str(exc)) from exc

        genres = data.get("genres")

        if not isinstance(genres, list):
            raise CommandError(
                "TMDB returned an invalid genres response."
            )

        created_count = 0
        updated_count = 0

        try:
            with transaction.atomic():
                for item in genres:
                    if not isinstance(item, dict):
                        continue

                    tmdb_id = item.get("id")
                    name = item.get("name")

                    if (
                        not isinstance(tmdb_id, int)
                        or isinstance(tmdb_id, bool)
                        or tmdb_id <= 0
                        or not isinstance(name, str)
                        or not name.strip()
                    ):
                        continue

                    _, created = Genre.objects.update_or_create(
                        tmdb_id=tmdb_id,
                        defaults={"name": name.strip()},
                    )

                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

        except Exception as exc:
            raise CommandError(
                f"Genre import failed: {exc}"
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Genre import completed successfully. "
                f"Created: {created_count}, "
                f"Updated: {updated_count}"
            )
        )