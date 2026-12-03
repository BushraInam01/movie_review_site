from django.db import models

class Genre(models.Model):
    """A movie genre imported from TMDB."""

    tmdb_id = models.PositiveIntegerField(
        unique=True,
    )

    name = models.CharField(
        max_length=100,
        unique=True,
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Genre"
        verbose_name_plural = "Genres"

    def __str__(self):
        return self.name


class Person(models.Model):
    """An actor, director, or other movie industry professional."""

    tmdb_id = models.PositiveIntegerField(
        unique=True,
    )

    name = models.CharField(
        max_length=200,
        db_index=True,
    )

    known_for_department = models.CharField(
        max_length=100,
        blank=True,
    )

    biography = models.TextField(
        blank=True,
    )

    profile_path = models.CharField(
        max_length=255,
        blank=True,
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Person"
        verbose_name_plural = "People"

    def __str__(self):
        return self.name


class Movie(models.Model):
    """A movie with metadata imported from TMDB."""

    tmdb_id = models.PositiveIntegerField(
        unique=True,
    )

    title = models.CharField(
        max_length=255,
        db_index=True,
    )

    original_title = models.CharField(
        max_length=255,
        blank=True,
    )

    overview = models.TextField(
        blank=True,
    )

    tagline = models.CharField(
        max_length=500,
        blank=True,
    )

    release_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
    )

    runtime = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        help_text="Movie duration in minutes.",
    )

    original_language = models.CharField(
        max_length=10,
        blank=True,
    )

    poster_path = models.CharField(
        max_length=255,
        blank=True,
    )

    backdrop_path = models.CharField(
        max_length=255,
        blank=True,
    )

    homepage = models.URLField(
        max_length=500,
        blank=True,
    )

    imdb_id = models.CharField(
        max_length=20,
        blank=True,
        db_index=True,
    )

    popularity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
    )

    tmdb_vote_average = models.DecimalField(
        max_digits=4,
        decimal_places=2,
        default=0,
    )

    tmdb_vote_count = models.PositiveIntegerField(
        default=0,
    )

    adult = models.BooleanField(
        default=False,
    )

    genres = models.ManyToManyField(
        Genre,
        related_name="movies",
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-popularity", "title"]
        indexes = [
            models.Index(
                fields=["-release_date", "title"],
                name="movie_release_title_idx",
            ),
            models.Index(
                fields=["-tmdb_vote_average"],
                name="movie_tmdb_rating_idx",
            ),
        ]
        verbose_name = "Movie"
        verbose_name_plural = "Movies"

    def __str__(self):
        return self.title


class MovieCredit(models.Model):
    """Connect a person to a movie as cast or crew."""

    class CreditType(models.TextChoices):
        CAST = "cast", "Cast"
        CREW = "crew", "Crew"

    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name="credits",
    )

    person = models.ForeignKey(
        Person,
        on_delete=models.CASCADE,
        related_name="movie_credits",
    )

    credit_type = models.CharField(
        max_length=10,
        choices=CreditType.choices,
    )

    character_name = models.CharField(
        max_length=255,
        blank=True,
        help_text="Character played by an actor.",
    )

    job = models.CharField(
        max_length=100,
        blank=True,
        help_text="Crew job, such as Director or Producer.",
    )

    department = models.CharField(
        max_length=100,
        blank=True,
    )

    display_order = models.PositiveIntegerField(
        default=0,
    )

    class Meta:
        ordering = ["display_order", "person__name"]
        constraints = [
            models.UniqueConstraint(
                fields=[
                    "movie",
                    "person",
                    "credit_type",
                    "job",
                    "character_name",
                ],
                name="unique_movie_person_credit",
            ),
        ]
        indexes = [
            models.Index(
                fields=["movie", "credit_type", "display_order"],
                name="credit_movie_type_order_idx",
            ),
        ]
        verbose_name = "Movie Credit"
        verbose_name_plural = "Movie Credits"

    def __str__(self):
        if self.credit_type == self.CreditType.CAST:
            role = self.character_name or "Cast"
        else:
            role = self.job or "Crew"

        return f"{self.person.name} - {role} ({self.movie.title})"