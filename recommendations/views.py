from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import TemplateView

from recommendations.services import get_recommendations_for_user


class RecommendationListView(LoginRequiredMixin, TemplateView):
    template_name = "recommendations/recommendation_list.html"
    login_url = "accounts:login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        recommendations = get_recommendations_for_user(
            user=self.request.user,
        )

        context["recommendations"] = recommendations
        context["has_personalized_recommendations"] = any(
            item["is_personalized"]
            for item in recommendations
        )

        return context