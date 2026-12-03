import requests

from django.conf import settings


class TMDBAPIError(Exception):
    """Raised when a TMDB API request fails."""


class TMDBService:
    """Reusable client for communicating with the TMDB API."""

    BASE_URL = "https://api.themoviedb.org/3"
    TIMEOUT = 15

    def __init__(self):
        self.token = settings.TMDB_API_READ_ACCESS_TOKEN

        if not self.token:
            raise TMDBAPIError(
                "TMDB API token is not configured."
            )

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        })

    def get(self, endpoint, params=None):
        """Send a GET request to a TMDB API endpoint."""

        url = f"{self.BASE_URL}/{endpoint.lstrip('/')}"

        try:
            response = self.session.get(
                url,
                params=params,
                timeout=self.TIMEOUT,
            )
            response.raise_for_status()

        except requests.Timeout as exc:
            raise TMDBAPIError(
                "TMDB API request timed out."
            ) from exc

        except requests.RequestException as exc:
            raise TMDBAPIError(
                f"TMDB API request failed: {exc}"
            ) from exc

        try:
            return response.json()
        except ValueError as exc:
            raise TMDBAPIError(
                "TMDB returned an invalid JSON response."
            ) from exc