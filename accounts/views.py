from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, UpdateView

from .forms import (
    CustomAuthenticationForm,
    CustomUserCreationForm,
    DigestPreferenceForm,
)
from .tokens import get_user_from_digest_unsubscribe_token


class RegisterView(CreateView):
    """Register a new user account."""

    form_class = CustomUserCreationForm
    template_name = "accounts/register.html"
    success_url = reverse_lazy("accounts:login")


class CustomLoginView(auth_views.LoginView):
    """Authenticate users using their email address."""

    form_class = CustomAuthenticationForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class CustomLogoutView(auth_views.LogoutView):
    """Log out the currently authenticated user."""


class DigestPreferencesView(LoginRequiredMixin, UpdateView):
    """Allow the logged-in user to update digest preferences."""

    form_class = DigestPreferenceForm
    template_name = "accounts/digest_preferences.html"
    success_url = reverse_lazy("accounts:digest_preferences")

    def get_object(self, queryset=None):
        return self.request.user


class DigestUnsubscribeView(View):
    """Allow a user to unsubscribe using a signed email link."""

    def get(self, request, token):
        user = get_user_from_digest_unsubscribe_token(token)

        if user is None:
            return render(
                request,
                "accounts/digest_unsubscribe_invalid.html",
                status=400,
            )

        return render(
            request,
            "accounts/digest_unsubscribe_confirm.html",
        )

    def post(self, request, token):
        user = get_user_from_digest_unsubscribe_token(token)

        if user is None:
            return render(
                request,
                "accounts/digest_unsubscribe_invalid.html",
                status=400,
            )

        user.receive_weekly_digest = False
        user.save(update_fields=["receive_weekly_digest"])

        return render(
            request,
            "accounts/digest_unsubscribe_complete.html",
        )


class PasswordResetView(auth_views.PasswordResetView):
    """Send a password reset email."""

    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.html"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    """Display password reset email confirmation."""

    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    """Allow users to set a new password using a valid reset link."""

    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class PasswordResetCompleteView(auth_views.PasswordResetCompleteView):
    """Display password reset completion."""

    template_name = "accounts/password_reset_complete.html"