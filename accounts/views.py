from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
from django.views.generic import CreateView

from .forms import (
    CustomAuthenticationForm,
    CustomUserCreationForm,
)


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
