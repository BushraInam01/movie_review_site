from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models
from django.utils import timezone

from .managers import CustomUserManager


class CustomUser(AbstractBaseUser, PermissionsMixin):
    """Custom user model with email-based authentication."""

    email = models.EmailField(
        unique=True,
        max_length=254,
    )

    full_name = models.CharField(
        max_length=150,
    )

    is_active = models.BooleanField(
        default=True,
    )

    is_staff = models.BooleanField(
        default=False,
    )

    receive_weekly_digest = models.BooleanField(
        default=True,
        help_text="Receive the weekly top movies email digest.",
    )

    date_joined = models.DateTimeField(
        default=timezone.now,
    )

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["-date_joined"]
        verbose_name = "User"
        verbose_name_plural = "Users"

    def __str__(self):
        return self.full_name or self.email