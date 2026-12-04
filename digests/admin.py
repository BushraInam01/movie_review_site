from django.contrib import admin

from digests.models import DigestDelivery


@admin.register(DigestDelivery)
class DigestDeliveryAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "period_start",
        "status",
        "attempt_count",
        "sent_at",
        "processing_started_at",
    )
    list_filter = ("status", "period_start")
    search_fields = (
        "user__email",
        "user__full_name",
        "last_error",
    )
    readonly_fields = (
        "user",
        "period_start",
        "status",
        "attempt_count",
        "processing_started_at",
        "sent_at",
        "last_error",
    )
    ordering = ("-period_start", "-id")
