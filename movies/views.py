from django.core.paginator import Paginator
from django.db.models import Avg
from django.views.generic import DetailView, ListView

from movies.models import Genre, Movie, MovieCredit
from reviews.models import Review
from watchlist.models import WatchlistItem


class MovieListView(ListView):
    """Display a paginated list of movies."""

    model = Movie
    template_name = "movies/movie_list.html"
    context_object_name = "movies"
    paginate_by = 12

    def get_queryset(self):
        queryset = (
            Movie.objects
            .prefetch_related("genres")
            .order_by("-popularity", "title")
        )

        genre_id = self.request.GET.get("genre")

        if genre_id and genre_id.isdigit():
            queryset = queryset.filter(genres__id=int(genre_id))

        search_query = self.request.GET.get("q", "").strip()

        if search_query:
            queryset = queryset.filter(title__icontains=search_query)

        return queryset.distinct()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["genres"] = Genre.objects.order_by("name")
        context["selected_genre"] = self.request.GET.get("genre", "")
        context["search_query"] = self.request.GET.get("q", "")

        return context


class MovieDetailView(DetailView):
    """Display movie information, credits, watchlist, and reviews."""

    model = Movie
    template_name = "movies/movie_detail.html"
    context_object_name = "movie"
    slug_field = "tmdb_id"
    slug_url_kwarg = "tmdb_id"

    REVIEWS_PER_PAGE = 10

    IMPORTANT_CREW_JOBS = [
        "Director",
        "Co-Director",
        "Writer",
        "Screenplay",
        "Story",
        "Producer",
        "Executive Producer",
        "Co-Producer",
        "Director of Photography",
        "Cinematography",
        "Editor",
        "Original Music Composer",
        "Music Supervisor",
        "Production Design",
        "Art Direction",
        "Casting",
        "Costume Design",
    ]

    def get_queryset(self):
        return Movie.objects.prefetch_related(
            "genres",
            "credits__person",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        credits = self.object.credits.select_related("person")

        context["cast"] = credits.filter(
            credit_type=MovieCredit.CreditType.CAST
        ).order_by("display_order", "person__name")

        crew = credits.filter(
            credit_type=MovieCredit.CreditType.CREW
        ).order_by("person__name", "job")

        context["key_crew"] = crew.filter(
            job__in=self.IMPORTANT_CREW_JOBS
        )

        context["additional_crew"] = crew.exclude(
            job__in=self.IMPORTANT_CREW_JOBS
        )

        # Watchlist information
        context["watchlist_item"] = None

        if self.request.user.is_authenticated:
            context["watchlist_item"] = WatchlistItem.objects.filter(
                user=self.request.user,
                movie=self.object,
            ).first()

        # Review summary uses all reviews, independently of pagination.
        all_movie_reviews = self.object.reviews.select_related(
            "user"
        ).order_by("-created_at", "-pk")

        context["review_summary"] = all_movie_reviews.aggregate(
            average_rating=Avg("rating"),
        )

        context["review_count"] = all_movie_reviews.count()

        context["user_review"] = None

        if self.request.user.is_authenticated:
            context["user_review"] = all_movie_reviews.filter(
                user=self.request.user
            ).first()

        # Only the reviews displayed on the current page are fetched.
        paginator = Paginator(
            all_movie_reviews,
            self.REVIEWS_PER_PAGE,
        )

        context["movie_reviews"] = paginator.get_page(
            self.request.GET.get("page")
        )

        return context