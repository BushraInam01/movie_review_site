from django.urls import path

from movies.views import MovieDetailView, MovieListView


app_name = "movies"

urlpatterns = [path( "", MovieListView.as_view(), name="movie-list"),
    path("<int:tmdb_id>/", MovieDetailView.as_view(), name="movie-detail"),
]