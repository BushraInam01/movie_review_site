from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AdminUserCreationForm,
    AuthenticationForm,
    UserChangeForm,
    UserCreationForm,
)


User = get_user_model()


class CustomUserAdminCreationForm(AdminUserCreationForm):
    """Admin form for creating users with email authentication."""

    class Meta:
        model = User
        fields = ("email", "full_name")


class CustomUserAdminChangeForm(UserChangeForm):
    """Admin form for updating existing users."""

    class Meta:
        model = User
        fields = "__all__"

class CustomUserCreationForm(UserCreationForm):
    """Registration form for the custom user model."""

    class Meta:
        model = User
        fields = (
            "full_name",
            "email",
        )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "An account with this email already exists."
            )

        return email


class CustomAuthenticationForm(AuthenticationForm):
    """Email-based login form."""

    username = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "placeholder": "Enter your email",
                "autocomplete": "email",
            }
        ),
    )

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()