from django.views.generic import TemplateView


class HomeView(TemplateView):
    """Display the movie review site's home page."""

    template_name = "core/home.html"