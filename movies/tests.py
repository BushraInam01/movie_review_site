from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Genre, Movie, MovieCredit, Person


class GenreModelTests(TestCase):
    """Test genre creation and uniqueness."""

    def test_create_genre(self):
        genre = Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        self.assertEqual(genre.name, "Action")
        self.assertEqual(genre.tmdb_id, 28)

    def test_genre_string_representation(self):
        genre = Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        self.assertEqual(str(genre), "Action")

    def test_tmdb_id_must_be_unique(self):
        Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Genre.objects.create(
                    tmdb_id=28,
                    name="Adventure",
                )

    def test_genre_name_must_be_unique(self):
        Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Genre.objects.create(
                    tmdb_id=12,
                    name="Action",
                )


class PersonModelTests(TestCase):
    """Test person creation and uniqueness."""

    def test_create_person(self):
        person = Person.objects.create(
            tmdb_id=500,
            name="Example Actor",
            known_for_department="Acting",
        )

        self.assertEqual(person.name, "Example Actor")
        self.assertEqual(
            person.known_for_department,
            "Acting",
        )

    def test_person_string_representation(self):
        person = Person.objects.create(
            tmdb_id=500,
            name="Example Actor",
        )

        self.assertEqual(str(person), "Example Actor")

    def test_person_tmdb_id_must_be_unique(self):
        Person.objects.create(
            tmdb_id=500,
            name="Example Actor",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Person.objects.create(
                    tmdb_id=500,
                    name="Another Actor",
                )


class MovieModelTests(TestCase):
    """Test movie fields and relationships."""

    def setUp(self):
        self.movie = Movie.objects.create(
            tmdb_id=550,
            title="Fight Club",
            original_title="Fight Club",
            overview="A movie overview.",
            release_date=date(1999, 10, 15),
            runtime=139,
            original_language="en",
            popularity=Decimal("85.500"),
            tmdb_vote_average=Decimal("8.43"),
            tmdb_vote_count=25000,
        )

    def test_create_movie(self):
        self.assertEqual(self.movie.title, "Fight Club")
        self.assertEqual(self.movie.tmdb_id, 550)
        self.assertEqual(self.movie.runtime, 139)
        self.assertEqual(
            self.movie.tmdb_vote_average,
            Decimal("8.43"),
        )

    def test_movie_string_representation(self):
        self.assertEqual(str(self.movie), "Fight Club")

    def test_movie_tmdb_id_must_be_unique(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Movie.objects.create(
                    tmdb_id=550,
                    title="Another Movie",
                )

    def test_movie_genre_many_to_many_relationship(self):
        action = Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        drama = Genre.objects.create(
            tmdb_id=18,
            name="Drama",
        )

        self.movie.genres.add(action, drama)

        self.assertEqual(self.movie.genres.count(), 2)
        self.assertIn(action, self.movie.genres.all())
        self.assertIn(drama, self.movie.genres.all())

        self.assertIn(self.movie, action.movies.all())

    def test_movie_default_ordering(self):
        another_movie = Movie.objects.create(
            tmdb_id=551,
            title="Another Movie",
            popularity=Decimal("90.000"),
        )

        movies = list(Movie.objects.all())

        self.assertEqual(
            movies,
            [another_movie, self.movie],
        )

    def test_movie_without_optional_data(self):
        movie = Movie.objects.create(
            tmdb_id=552,
            title="New Movie",
        )

        self.assertIsNone(movie.release_date)
        self.assertIsNone(movie.runtime)
        self.assertEqual(movie.overview, "")
        self.assertEqual(movie.original_language, "")


class MovieCreditModelTests(TestCase):
    """Test cast and crew relationships."""

    def setUp(self):
        self.movie = Movie.objects.create(
            tmdb_id=550,
            title="Fight Club",
        )

        self.actor = Person.objects.create(
            tmdb_id=819,
            name="Example Actor",
            known_for_department="Acting",
        )

        self.director = Person.objects.create(
            tmdb_id=820,
            name="Example Director",
            known_for_department="Directing",
        )

    def test_create_cast_credit(self):
        credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Narrator",
            display_order=0,
        )

        self.assertEqual(credit.credit_type, "cast")
        self.assertEqual(credit.character_name, "Narrator")
        self.assertEqual(credit.movie, self.movie)
        self.assertEqual(credit.person, self.actor)

    def test_create_crew_credit(self):
        credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.director,
            credit_type=MovieCredit.CreditType.CREW,
            job="Director",
            department="Directing",
        )

        self.assertEqual(credit.credit_type, "crew")
        self.assertEqual(credit.job, "Director")
        self.assertEqual(credit.department, "Directing")

    def test_cast_and_crew_are_distinguished(self):
        cast_credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Narrator",
        )

        crew_credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.director,
            credit_type=MovieCredit.CreditType.CREW,
            job="Director",
        )

        self.assertEqual(
            self.movie.credits.filter(
                credit_type=MovieCredit.CreditType.CAST
            ).count(),
            1,
        )

        self.assertEqual(
            self.movie.credits.filter(
                credit_type=MovieCredit.CreditType.CREW
            ).count(),
            1,
        )

        self.assertEqual(cast_credit.person, self.actor)
        self.assertEqual(crew_credit.person, self.director)

    def test_duplicate_credit_is_not_allowed(self):
        credit_data = {
            "movie": self.movie,
            "person": self.actor,
            "credit_type": MovieCredit.CreditType.CAST,
            "character_name": "Narrator",
        }

        MovieCredit.objects.create(**credit_data)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MovieCredit.objects.create(**credit_data)

    def test_same_person_can_have_different_credits(self):
        MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Narrator",
        )

        second_credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Tyler Durden",
        )

        self.assertEqual(
            self.movie.credits.filter(
                person=self.actor
            ).count(),
            2,
        )

        self.assertEqual(
            second_credit.character_name,
            "Tyler Durden",
        )

    def test_credit_string_representation(self):
        credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Narrator",
        )

        self.assertEqual(
            str(credit),
            "Example Actor - Narrator (Fight Club)",
        )

    def test_credit_default_ordering(self):
        second_actor = Person.objects.create(
            tmdb_id=821,
            name="Another Actor",
        )

        later_credit = MovieCredit.objects.create(
            movie=self.movie,
            person=second_actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Second Character",
            display_order=2,
        )

        first_credit = MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="First Character",
            display_order=0,
        )

        credits = list(self.movie.credits.all())

        self.assertEqual(
            credits,
            [first_credit, later_credit],
        )


class MovieListViewTests(TestCase):
    """Test movie listing, search, filtering, and pagination."""

    def setUp(self):
        self.url = reverse("movies:movie-list")

        self.action = Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )

        self.drama = Genre.objects.create(
            tmdb_id=18,
            name="Drama",
        )

        self.iron_man = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
            popularity=Decimal("110.368"),
        )
        self.iron_man.genres.add(self.action)

        self.fight_club = Movie.objects.create(
            tmdb_id=550,
            title="Fight Club",
            popularity=Decimal("85.500"),
        )
        self.fight_club.genres.add(self.drama)

    def test_movie_list_returns_success(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "movies/movie_list.html")
        self.assertContains(response, "Iron Man")
        self.assertContains(response, "Fight Club")

    def test_search_filters_movies_by_title(self):
        response = self.client.get(
            self.url,
            {"q": "Iron Man"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(
            response.context["movies"],
            [self.iron_man],
        )

    def test_search_is_case_insensitive(self):
        response = self.client.get(
            self.url,
            {"q": "iron man"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(
            response.context["movies"],
            [self.iron_man],
        )

    def test_genre_filter_returns_matching_movies(self):
        response = self.client.get(
            self.url,
            {"genre": str(self.action.pk)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(
            response.context["movies"],
            [self.iron_man],
        )

    def test_search_and_genre_filter_work_together(self):
        response = self.client.get(
            self.url,
            {
                "q": "Iron",
                "genre": str(self.action.pk),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(
            response.context["movies"],
            [self.iron_man],
        )

    def test_invalid_genre_filter_does_not_crash(self):
        response = self.client.get(
            self.url,
            {"genre": "invalid"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["movies"].count(),
            2,
        )

    def test_movie_list_is_paginated(self):
        for number in range(13):
            Movie.objects.create(
                tmdb_id=6000 + number,
                title=f"Pagination Movie {number}",
                popularity=Decimal("10.000"),
            )

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["paginator"].num_pages,
            2,
        )
        self.assertEqual(
            len(response.context["movies"]),
            12,
        )

    def test_second_page_displays_remaining_movies(self):
        for number in range(13):
            Movie.objects.create(
                tmdb_id=6000 + number,
                title=f"Pagination Movie {number}",
                popularity=Decimal("10.000"),
            )

        response = self.client.get(
            self.url,
            {"page": 2},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            len(response.context["movies"]),
            3,
        )


class MovieDetailViewTests(TestCase):
    """Test movie details, cast, and crew presentation."""

    def setUp(self):
        self.movie = Movie.objects.create(
            tmdb_id=1726,
            title="Iron Man",
            overview="A superhero movie.",
        )

        self.action = Genre.objects.create(
            tmdb_id=28,
            name="Action",
        )
        self.movie.genres.add(self.action)

        self.actor = Person.objects.create(
            tmdb_id=1001,
            name="Example Actor",
        )

        self.director = Person.objects.create(
            tmdb_id=1002,
            name="Example Director",
        )

        self.stunt_person = Person.objects.create(
            tmdb_id=1003,
            name="Example Stunt Performer",
        )

        MovieCredit.objects.create(
            movie=self.movie,
            person=self.actor,
            credit_type=MovieCredit.CreditType.CAST,
            character_name="Tony Stark",
            display_order=0,
        )

        MovieCredit.objects.create(
            movie=self.movie,
            person=self.director,
            credit_type=MovieCredit.CreditType.CREW,
            job="Director",
            department="Directing",
        )

        MovieCredit.objects.create(
            movie=self.movie,
            person=self.stunt_person,
            credit_type=MovieCredit.CreditType.CREW,
            job="Utility Stunts",
            department="Crew",
        )

        self.url = reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )

    def test_movie_detail_returns_success(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "movies/movie_detail.html")
        self.assertEqual(response.context["movie"], self.movie)
        self.assertContains(response, "Iron Man")
        self.assertContains(response, "A superhero movie.")

    def test_movie_detail_displays_genres(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Action")

    def test_movie_detail_displays_cast(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        cast = response.context["cast"]

        self.assertEqual(cast.count(), 1)
        self.assertEqual(cast.first().person, self.actor)
        self.assertEqual(cast.first().character_name, "Tony Stark")

    def test_movie_detail_separates_key_and_additional_crew(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        key_crew = response.context["key_crew"]
        additional_crew = response.context["additional_crew"]

        self.assertEqual(key_crew.count(), 1)
        self.assertEqual(
            key_crew.first().person,
            self.director,
        )

        self.assertEqual(additional_crew.count(), 1)
        self.assertEqual(
            additional_crew.first().person,
            self.stunt_person,
        )

    def test_movie_detail_displays_crew_accordion(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Key Crew")
        self.assertContains(response, "Additional Crew")
        self.assertContains(response, "View All Additional Crew")

    def test_movie_detail_returns_404_for_unknown_movie(self):
        response = self.client.get(
            reverse(
                "movies:movie-detail",
                kwargs={"tmdb_id": 99999999},
            )
        )

        self.assertEqual(response.status_code, 404)