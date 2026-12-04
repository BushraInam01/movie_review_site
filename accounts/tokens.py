from django.contrib.auth import get_user_model
from django.core import signing


DIGEST_UNSUBSCRIBE_SALT = "accounts.weekly_digest.unsubscribe"
DIGEST_UNSUBSCRIBE_MAX_AGE = 60 * 60 * 24 * 30


def make_digest_unsubscribe_token(user):
    """Create a signed, time-limited unsubscribe token."""

    return signing.dumps(
        {"user_id": user.pk},
        salt=DIGEST_UNSUBSCRIBE_SALT,
        compress=True,
    )


def get_user_from_digest_unsubscribe_token(token):
    """Return the token's user or None for invalid/expired tokens."""

    try:
        payload = signing.loads(
            token,
            salt=DIGEST_UNSUBSCRIBE_SALT,
            max_age=DIGEST_UNSUBSCRIBE_MAX_AGE,
        )
    except (signing.BadSignature, signing.SignatureExpired):
        return None

    if not isinstance(payload, dict):
        return None

    user_id = payload.get("user_id")

    if user_id is None:
        return None

    User = get_user_model()

    return User.objects.filter(pk=user_id).first()