from django.urls import path

from .views import (
    RegisterView,
    CustomLoginView,
    CustomLogoutView,
    DigestPreferencesView,
    DigestUnsubscribeView,
    PasswordResetView,
    PasswordResetDoneView,
    PasswordResetConfirmView,
    PasswordResetCompleteView,
)

app_name = "accounts"

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", CustomLoginView.as_view(), name="login"),
    path("logout/", CustomLogoutView.as_view(), name="logout"),
    path("digest-preferences/", DigestPreferencesView.as_view(), name="digest_preferences"),
    path("digest/unsubscribe/<str:token>/", DigestUnsubscribeView.as_view(), name="digest_unsubscribe"),
    path("password-reset/", PasswordResetView.as_view(), name="password_reset"),
    path("password-reset/done/", PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("password-reset/confirm/<uidb64>/<token>/", PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("password-reset/complete/", PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]