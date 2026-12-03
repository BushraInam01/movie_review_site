from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from movies.models import Movie, Person, MovieCredit
from movies.services.tmdb import TMDBAPIError, TMDBService


class Command(BaseCommand):
    help = "Import movie cast and crew from TMDB."

    def handle(self, *args, **options):
        try:
            service = TMDBService()
        except TMDBAPIError as exc:
            raise CommandError(str(exc)) from exc

        movies = Movie.objects.exclude(tmdb_id__isnull=True)

        created_count = 0
        updated_count = 0
        skipped_count = 0

        for movie in movies.iterator():
            self.stdout.write(
                f"Fetching credits: {movie.title}"
            )

            try:
                data = service.get(
                    f"movie/{movie.tmdb_id}/credits",
                    params={"language": "en-US"},
                )
            except TMDBAPIError as exc:
                raise CommandError(
                    f"Failed to fetch credits for "
                    f"{movie.title}: {exc}"
                ) from exc

            if not isinstance(data, dict):
                skipped_count += 1
                continue

            cast = data.get("cast", [])
            crew = data.get("crew", [])

            if not isinstance(cast, list):
                cast = []

            if not isinstance(crew, list):
                crew = []

            try:
                with transaction.atomic():
                    for item in cast:
                        result = self.import_credit(
                            movie,
                            item,
                            MovieCredit.CreditType.CAST,
                        )

                        if result is None:
                            skipped_count += 1
                        elif result:
                            created_count += 1
                        else:
                            updated_count += 1

                    for item in crew:
                        result = self.import_credit(
                            movie,
                            item,
                            MovieCredit.CreditType.CREW,
                        )

                        if result is None:
                            skipped_count += 1
                        elif result:
                            created_count += 1
                        else:
                            updated_count += 1

            except Exception as exc:
                raise CommandError(
                    f"Credit import failed for "
                    f"{movie.title}: {exc}"
                ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Credit import completed successfully. "
                f"Created: {created_count}, "
                f"Updated: {updated_count}, "
                f"Skipped: {skipped_count}"
            )
        )

    @staticmethod
    def import_credit(movie, item, credit_type):
        if not isinstance(item, dict):
            return None

        tmdb_id = item.get("id")
        name = item.get("name")

        if (
            not isinstance(tmdb_id, int)
            or isinstance(tmdb_id, bool)
            or tmdb_id <= 0
            or not isinstance(name, str)
            or not name.strip()
        ):
            return None

        is_cast = credit_type == MovieCredit.CreditType.CAST

        department = (
            item.get("known_for_department") or "Acting"
            if is_cast
            else item.get("department") or ""
        )

        person, _ = Person.objects.update_or_create(
            tmdb_id=tmdb_id,
            defaults={
                "name": name.strip(),
                "known_for_department": department,
                "profile_path": item.get("profile_path") or "",
            },
        )

        character_name = (
            (item.get("character") or "")[:255]
            if is_cast
            else ""
        )

        job = (
            ""
            if is_cast
            else (item.get("job") or "")[:100]
        )

        display_order = item.get("order", 0) if is_cast else 0

        if (
            not isinstance(display_order, int)
            or isinstance(display_order, bool)
            or display_order < 0
        ):
            display_order = 0

        _, created = MovieCredit.objects.update_or_create(
            movie=movie,
            person=person,
            credit_type=credit_type,
            job=job,
            character_name=character_name,
            defaults={
                "department": department,
                "display_order": display_order,
            },
        )

        return created