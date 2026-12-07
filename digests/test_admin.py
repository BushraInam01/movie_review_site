from datetime import date

from django.contrib import admin
from django.test import TestCase
from django.urls import reverse

from accounts.models import CustomUser
from digests.models import DigestDelivery


class DigestDeliveryAdminTests(TestCase):

    def setUp(self):
        self.admin_user = CustomUser.objects.create_superuser(
            email="admin@example.com",
            full_name="Admin User",
            password="TestPassword123!",
        )
        self.client.force_login(self.admin_user)

        self.user1 = CustomUser.objects.create_user(
            email="digest1@example.com",
            full_name="Digest User One",
            password="TestPassword123!",
        )
        self.user2 = CustomUser.objects.create_user(
            email="digest2@example.com",
            full_name="Digest User Two",
            password="TestPassword123!",
        )

        self.sent_delivery = DigestDelivery.objects.create(
            user=self.user1,
            period_start=date(2026, 11, 30),
            status=DigestDelivery.Status.SENT,
            attempt_count=1,
        )
        self.failed_delivery = DigestDelivery.objects.create(
            user=self.user2,
            period_start=date(2026, 11, 30),
            status=DigestDelivery.Status.FAILED,
            attempt_count=2,
            last_error="Unique SMTP connection failure",
        )

        self.changelist_url = reverse(
            "admin:digests_digestdelivery_changelist",
        )

    def test_admin_changelist_is_accessible(self):
        response = self.client.get(self.changelist_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Digest User One")
        self.assertContains(response, "Digest User Two")

    def test_status_filter_shows_only_matching_deliveries(self):
        response = self.client.get(
            self.changelist_url,
            {"status__exact": DigestDelivery.Status.FAILED},
        )

        self.assertEqual(response.status_code, 200)

        deliveries = list(response.context["cl"].result_list)

        self.assertEqual(
            [delivery.pk for delivery in deliveries],
            [self.failed_delivery.pk],
        )

    def test_error_search_finds_matching_delivery(self):
        response = self.client.get(
            self.changelist_url,
            {"q": "Unique SMTP connection failure"},
        )

        self.assertEqual(response.status_code, 200)

        deliveries = list(response.context["cl"].result_list)

        self.assertEqual(
            [delivery.pk for delivery in deliveries],
            [self.failed_delivery.pk],
        )

    def test_delivery_fields_are_read_only(self):
        change_url = reverse(
            "admin:digests_digestdelivery_change",
            args=[self.failed_delivery.pk],
        )

        response = self.client.get(change_url)

        self.assertEqual(response.status_code, 200)

        model_admin = admin.site.get_model_admin(DigestDelivery)
        readonly_fields = model_admin.get_readonly_fields(
            response.wsgi_request,
            self.failed_delivery,
        )

        expected_readonly_fields = {
            "user",
            "period_start",
            "status",
            "attempt_count",
            "processing_started_at",
            "sent_at",
            "last_error",
        }

        self.assertTrue(
            expected_readonly_fields.issubset(set(readonly_fields)),
        )

        form_fields = response.context["adminform"].form.fields

        for field_name in expected_readonly_fields:
            self.assertNotIn(field_name, form_fields)
