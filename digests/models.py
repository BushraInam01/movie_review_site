from django.conf import settings
from django.db import models


class DigestDelivery(models.Model):
    """Track weekly digest delivery for each user."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        ABANDONED = "abandoned", "Abandoned"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="digest_deliveries",
    )

    period_start = models.DateField()

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    processing_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    sent_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_error = models.TextField(
        blank=True,
        default="",
    )

    class Meta:
        ordering = ["-period_start"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "period_start"],
                name="unique_user_digest_period",
            ),
        ]

    def __str__(self):
        return (
            f"{self.user.email} - "
            f"{self.period_start} - {self.status}"
        )
