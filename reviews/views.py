from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Avg
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, UpdateView

from movies.models import Movie

from .forms import ReviewForm
from .models import Review


class ReviewCreateView(LoginRequiredMixin, CreateView):
    model = Review
    form_class = ReviewForm
    template_name = "reviews/review_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.movie = get_object_or_404(
            Movie,
            tmdb_id=kwargs["tmdb_id"],
        )

        if request.user.is_authenticated and Review.objects.filter(
            user=request.user,
            movie=self.movie,
        ).exists():
            messages.info(
                request,
                "You have already reviewed this movie. You can edit your review.",
            )
            return redirect(
                "reviews:review-update",
                pk=Review.objects.get(
                    user=request.user,
                    movie=self.movie,
                ).pk,
            )

        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.user = self.request.user
        form.instance.movie = self.movie

        messages.success(self.request, "Your review was submitted successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.movie.tmdb_id},
        )


class ReviewUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Review
    form_class = ReviewForm
    template_name = "reviews/review_form.html"

    def test_func(self):
        return self.get_object().user_id == self.request.user.id

    def form_valid(self, form):
        messages.success(self.request, "Your review was updated successfully.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": self.object.movie.tmdb_id},
        )


class ReviewDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Review
    template_name = "reviews/review_confirm_delete.html"

    def test_func(self):
        return self.get_object().user_id == self.request.user.id

    def get_success_url(self):
        movie_id = self.object.movie.tmdb_id
        messages.success(self.request, "Your review was deleted successfully.")

        return reverse(
            "movies:movie-detail",
            kwargs={"tmdb_id": movie_id},
        )