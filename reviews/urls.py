from django.urls import path

from .views import (
    ReviewCreateView,
    ReviewDeleteView,
    ReviewUpdateView,
)

app_name = "reviews"

urlpatterns = [
    path("movie/<int:tmdb_id>/create/", ReviewCreateView.as_view(), name="review-create"),
    path("<int:pk>/edit/", ReviewUpdateView.as_view(), name="review-update"),
    path("<int:pk>/delete/", ReviewDeleteView.as_view(), name="review-delete"),
]