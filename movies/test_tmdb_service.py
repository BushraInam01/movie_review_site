import requests

from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from movies.services.tmdb import TMDBAPIError, TMDBService


@override_settings(TMDB_API_READ_ACCESS_TOKEN="test-token")
class TMDBServiceTests(SimpleTestCase):
    """Test the TMDB API service."""

    def setUp(self):
        self.session_patcher = patch(
            "movies.services.tmdb.requests.Session"
        )
        self.mock_session_class = self.session_patcher.start()

        self.addCleanup(self.session_patcher.stop)

        self.mock_session = self.mock_session_class.return_value
        self.service = TMDBService()

    def test_session_uses_bearer_token(self):
        headers = self.mock_session.headers

        self.assertEqual(
            headers.update.call_args[0][0]["Authorization"],
            "Bearer test-token",
        )

    def test_get_returns_json_response(self):
        response = Mock()
        response.json.return_value = {
            "id": 28,
            "name": "Action",
        }
        self.mock_session.get.return_value = response

        result = self.service.get("genre/movie/list")

        self.assertEqual(
            result,
            {"id": 28, "name": "Action"},
        )
        response.raise_for_status.assert_called_once()

    def test_get_uses_correct_url_and_timeout(self):
        response = Mock()
        response.json.return_value = {}
        self.mock_session.get.return_value = response

        self.service.get(
            "/movie/550",
            params={"language": "en-US"},
        )

        self.mock_session.get.assert_called_once_with(
            "https://api.themoviedb.org/3/movie/550",
            params={"language": "en-US"},
            timeout=15,
        )

    def test_get_handles_timeout(self):
        self.mock_session.get.side_effect = requests.Timeout

        with self.assertRaisesMessage(
            TMDBAPIError,
            "TMDB API request timed out.",
        ):
            self.service.get("movie/550")

    def test_get_handles_request_error(self):
        self.mock_session.get.side_effect = (
            requests.RequestException("Connection failed")
        )

        with self.assertRaisesMessage(
            TMDBAPIError,
            "TMDB API request failed",
        ):
            self.service.get("movie/550")

    def test_get_handles_invalid_json(self):
        response = Mock()
        response.json.side_effect = ValueError(
            "Invalid JSON"
        )
        self.mock_session.get.return_value = response

        with self.assertRaisesMessage(
            TMDBAPIError,
            "TMDB returned an invalid JSON response.",
        ):
            self.service.get("movie/550")


class TMDBServiceConfigurationTests(SimpleTestCase):
    """Test TMDB service configuration."""

    @override_settings(TMDB_API_READ_ACCESS_TOKEN="")
    def test_missing_token_raises_error(self):
        with self.assertRaisesMessage(
            TMDBAPIError,
            "TMDB API token is not configured.",
        ):
            TMDBService()