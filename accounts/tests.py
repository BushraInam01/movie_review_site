from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import (
    RequestFactory,
    TestCase,
    override_settings,
)
from django.urls import reverse

from .forms import (
    CustomAuthenticationForm,
    CustomUserCreationForm,
    CustomUserAdminCreationForm,
    CustomUserAdminChangeForm,
)
from .tokens import make_digest_unsubscribe_token


User = get_user_model()


class CustomUserManagerTests(TestCase):
    """Tests for custom user creation and authentication."""

    def test_create_user_successfully(self):
        user = User.objects.create_user(
            email="bushra@example.com",
            password="StrongPassword123!",
            full_name="Bushra Inam",
        )

        self.assertEqual(user.email, "bushra@example.com")
        self.assertEqual(user.full_name, "Bushra Inam")
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_email_is_normalized(self):
        user = User.objects.create_user(
            email="Bushra@EXAMPLE.COM",
            password="StrongPassword123!",
            full_name="Bushra Inam",
        )

        self.assertEqual(user.email, "bushra@example.com")

    def test_password_is_hashed(self):
        raw_password = "StrongPassword123!"

        user = User.objects.create_user(
            email="bushra@example.com",
            password=raw_password,
            full_name="Bushra Inam",
        )

        self.assertNotEqual(user.password, raw_password)
        self.assertTrue(user.check_password(raw_password))

    def test_create_user_without_email_raises_error(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="",
                password="StrongPassword123!",
                full_name="Bushra Inam",
            )

    def test_create_superuser_successfully(self):
        admin = User.objects.create_superuser(
            email="admin@example.com",
            password="StrongPassword123!",
            full_name="Admin User",
        )

        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_superuser_requires_staff_status(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com",
                password="StrongPassword123!",
                full_name="Admin User",
                is_staff=False,
            )

    def test_superuser_requires_superuser_status(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="admin@example.com",
                password="StrongPassword123!",
                full_name="Admin User",
                is_superuser=False,
            )

    def test_string_representation(self):
        user = User.objects.create_user(
            email="bushra@example.com",
            password="StrongPassword123!",
            full_name="Bushra Inam",
        )

        self.assertEqual(str(user), "Bushra Inam")


class RegistrationFormTests(TestCase):
    """Tests for user registration form."""

    def test_valid_registration_form(self):
        form = CustomUserCreationForm(
            data={
                "full_name": "Bushra Inam",
                "email": "bushra@example.com",
                "password1": "MovieFan!9284xyz",
                "password2": "MovieFan!9284xyz",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(
            email="bushra@example.com",
            password="ExistingPass!9284",
            full_name="Existing User",
        )

        form = CustomUserCreationForm(
            data={
                "full_name": "Another User",
                "email": "BUSHRA@EXAMPLE.COM",
                "password1": "MovieFan!9284xyz",
                "password2": "MovieFan!9284xyz",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    def test_password_mismatch_is_rejected(self):
        form = CustomUserCreationForm(
            data={
                "full_name": "Bushra Inam",
                "email": "bushra@example.com",
                "password1": "MovieFan!9284xyz",
                "password2": "DifferentPass!9284",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_registration_saves_hashed_password(self):
        form = CustomUserCreationForm(
            data={
                "full_name": "Bushra Inam",
                "email": "bushra@example.com",
                "password1": "MovieFan!9284xyz",
                "password2": "MovieFan!9284xyz",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)

        user = form.save()

        self.assertEqual(user.email, "bushra@example.com")
        self.assertTrue(user.check_password("MovieFan!9284xyz"))
        self.assertNotEqual(user.password, "MovieFan!9284xyz")


class AuthenticationFormTests(TestCase):
    """Tests for email-based login form."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="bushra@example.com",
            password="MovieFan!9284xyz",
            full_name="Bushra Inam",
        )

        self.request = RequestFactory().post("/accounts/login/")

    def test_login_with_valid_email(self):
        form = CustomAuthenticationForm(
            request=self.request,
            data={
                "username": "bushra@example.com",
                "password": "MovieFan!9284xyz",
            },
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.get_user(), self.user)

    def test_login_with_uppercase_email(self):
        form = CustomAuthenticationForm(
            request=self.request,
            data={
                "username": "BUSHRA@EXAMPLE.COM",
                "password": "MovieFan!9284xyz",
            },
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.get_user(), self.user)

    def test_login_with_wrong_password_fails(self):
        form = CustomAuthenticationForm(
            request=self.request,
            data={
                "username": "bushra@example.com",
                "password": "WrongPassword123!",
            },
        )

        self.assertFalse(form.is_valid())


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"
)
class AuthenticationViewTests(TestCase):
    """Tests for authentication views and password reset workflow."""

    def setUp(self):
        mail.outbox = []

        self.user = User.objects.create_user(
            email="viewer@example.com",
            password="MovieFan!9284xyz",
            full_name="Movie Viewer",
        )

    def get_password_reset_path(self):
        """Extract the password reset path from the sent email."""

        self.client.post(
            reverse("accounts:password_reset"),
            {"email": "viewer@example.com"},
        )

        self.assertEqual(len(mail.outbox), 1)

        email_body = mail.outbox[0].body

        reset_link = next(
            line.strip()
            for line in email_body.splitlines()
            if line.strip().startswith("http://")
        )

        return reset_link.split("testserver", 1)[1]

    def test_registration_page_loads(self):
        response = self.client.get(
            reverse("accounts:register")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/register.html")

    def test_user_can_register(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "full_name": "New Viewer",
                "email": "newviewer@example.com",
                "password1": "MovieFan!9284xyz",
                "password2": "MovieFan!9284xyz",
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:login"),
        )

        self.assertTrue(
            User.objects.filter(
                email="newviewer@example.com"
            ).exists()
        )

    def test_login_page_loads(self):
        response = self.client.get(
            reverse("accounts:login")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")

    def test_user_can_login(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "viewer@example.com",
                "password": "MovieFan!9284xyz",
            },
        )

        self.assertRedirects(
            response,
            reverse("core:home"),
        )

        self.assertIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_user_can_logout(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:logout")
        )

        self.assertRedirects(
            response,
            reverse("core:home"),
        )

        self.assertNotIn(
            "_auth_user_id",
            self.client.session,
        )

    def test_password_reset_page_loads(self):
        response = self.client.get(
            reverse("accounts:password_reset")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "accounts/password_reset.html",
        )

    def test_password_reset_sends_email(self):
        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "viewer@example.com"},
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_done"),
        )

        self.assertEqual(len(mail.outbox), 1)

    def test_password_reset_does_not_reveal_unknown_email(self):
        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "unknown@example.com"},
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_done"),
        )

        self.assertEqual(len(mail.outbox), 0)

    def test_password_reset_confirm_page_with_valid_token(self):
        reset_path = self.get_password_reset_path()

        response = self.client.get(
            reset_path,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Set New Password")

    def test_password_reset_confirm_rejects_invalid_token(self):
        response = self.client.get(
            reverse(
                "accounts:password_reset_confirm",
                kwargs={
                    "uidb64": "invalid",
                    "token": "invalid-token",
                },
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid Reset Link")

    def test_password_reset_changes_user_password(self):
        reset_path = self.get_password_reset_path()

        response = self.client.get(
            reset_path,
            follow=True,
        )

        self.assertEqual(response.status_code, 200)

        reset_url = response.request["PATH_INFO"]

        response = self.client.post(
            reset_url,
            {
                "new_password1": "NewMoviePass!9284",
                "new_password2": "NewMoviePass!9284",
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_complete"),
        )

        self.user.refresh_from_db()

        self.assertTrue(
            self.user.check_password("NewMoviePass!9284")
        )

        self.assertFalse(
            self.user.check_password("MovieFan!9284xyz")
        )


class CustomUserAdminTests(TestCase):
    """Tests for custom user administration."""

    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="AdminPass!9284",
            full_name="Admin User",
        )

        self.user = User.objects.create_user(
            email="viewer@example.com",
            password="MovieFan!9284xyz",
            full_name="Movie Viewer",
        )

        self.client.force_login(self.admin_user)

    def test_admin_add_page_loads(self):
        response = self.client.get(
            reverse("admin:accounts_customuser_add")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Email")
        self.assertContains(response, "Full name")

    def test_admin_can_create_user(self):
        response = self.client.post(
            reverse("admin:accounts_customuser_add"),
            {
                "email": "newviewer@example.com",
                "full_name": "New Viewer",
                "password1": "NewViewer!9284xyz",
                "password2": "NewViewer!9284xyz",
                "is_active": "on",
                "is_staff": "",
            },
        )

        new_user = User.objects.get(
            email="newviewer@example.com"
        )

        self.assertRedirects(
            response,
            reverse(
                "admin:accounts_customuser_change",
                args=[new_user.pk],
            ),
        )

        self.assertEqual(new_user.full_name, "New Viewer")
        self.assertTrue(
            new_user.check_password("NewViewer!9284xyz")
        )
        self.assertFalse(new_user.is_staff)

    def test_admin_change_page_loads(self):
        response = self.client.get(
            reverse(
                "admin:accounts_customuser_change",
                args=[self.user.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(
            response.context["adminform"].form,
            CustomUserAdminChangeForm,
        )

    def test_admin_creation_form_uses_custom_user_model(self):
        form = CustomUserAdminCreationForm()

        self.assertEqual(form._meta.model, User)
        self.assertIn("email", form.fields)
        self.assertIn("full_name", form.fields)
        self.assertNotIn("username", form.fields)

    def test_admin_change_form_uses_custom_user_model(self):
        form = CustomUserAdminChangeForm(instance=self.user)

        self.assertEqual(form._meta.model, User)
        self.assertIn("email", form.fields)
        self.assertIn("full_name", form.fields)
        self.assertNotIn("username", form.fields)


class DigestPreferencesViewTests(TestCase):
    """Tests for user weekly digest preferences."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="viewer@example.com",
            password="MovieFan!9284xyz",
            full_name="Movie Viewer",
        )

        self.other_user = User.objects.create_user(
            email="other@example.com",
            password="OtherMovie!9284xyz",
            full_name="Other Viewer",
        )

        self.url = reverse("accounts:digest_preferences")

    def test_digest_preference_is_enabled_by_default(self):
        self.assertTrue(self.user.receive_weekly_digest)

    def test_login_is_required(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.url}",
        )

    def test_authenticated_user_can_view_preferences(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "accounts/digest_preferences.html",
        )

    def test_user_can_disable_weekly_digest(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {})

        self.assertRedirects(response, self.url)

        self.user.refresh_from_db()

        self.assertFalse(self.user.receive_weekly_digest)

    def test_user_can_enable_weekly_digest(self):
        self.user.receive_weekly_digest = False
        self.user.save(update_fields=["receive_weekly_digest"])

        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {"receive_weekly_digest": "on"},
        )

        self.assertRedirects(response, self.url)

        self.user.refresh_from_db()

        self.assertTrue(self.user.receive_weekly_digest)

    def test_user_can_only_update_own_preferences(self):
        self.client.force_login(self.user)

        self.client.post(self.url, {})

        self.user.refresh_from_db()
        self.other_user.refresh_from_db()

        self.assertFalse(self.user.receive_weekly_digest)
        self.assertTrue(self.other_user.receive_weekly_digest)


class DigestUnsubscribeViewTests(TestCase):
    """Tests for signed weekly digest unsubscribe links."""

    def setUp(self):
        self.user = User.objects.create_user(
            email="unsubscribe@example.com",
            password="MovieFan!9284xyz",
            full_name="Unsubscribe User",
        )

        self.token = make_digest_unsubscribe_token(self.user)

        self.url = reverse(
            "accounts:digest_unsubscribe",
            kwargs={"token": self.token},
        )

    def test_valid_link_displays_confirmation_page(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "accounts/digest_unsubscribe_confirm.html",
        )
        self.assertContains(response, "Confirm Unsubscribe")

    def test_get_request_does_not_unsubscribe_user(self):
        self.client.get(self.url)

        self.user.refresh_from_db()

        self.assertTrue(self.user.receive_weekly_digest)

    def test_post_request_unsubscribes_user(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "accounts/digest_unsubscribe_complete.html",
        )

        self.user.refresh_from_db()

        self.assertFalse(self.user.receive_weekly_digest)

    def test_invalid_token_does_not_unsubscribe_user(self):
        invalid_url = reverse(
            "accounts:digest_unsubscribe",
            kwargs={"token": "invalid-token"},
        )

        response = self.client.get(invalid_url)

        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(
            response,
            "accounts/digest_unsubscribe_invalid.html",
        )

        self.user.refresh_from_db()

        self.assertTrue(self.user.receive_weekly_digest)

    def test_invalid_token_post_does_not_change_preference(self):
        invalid_url = reverse(
            "accounts:digest_unsubscribe",
            kwargs={"token": "invalid-token"},
        )

        response = self.client.post(invalid_url)

        self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()

        self.assertTrue(self.user.receive_weekly_digest)

    def test_expired_token_does_not_unsubscribe_user(self):
        with patch(
            "accounts.views.get_user_from_digest_unsubscribe_token",
            return_value=None,
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 400)

        self.user.refresh_from_db()

        self.assertTrue(self.user.receive_weekly_digest)