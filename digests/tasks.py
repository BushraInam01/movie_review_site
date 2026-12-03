from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from digests.services import get_weekly_top_movies


@shared_task
def send_weekly_top_movies_digest():
    """Email the weekly top movies to every active user."""

    User = get_user_model()
    movies = get_weekly_top_movies()

    if not movies:
        return {
            "sent": 0,
            "reason": "No reviewed movies available.",
        }

    users = User.objects.filter(
        is_active=True,
    ).exclude(
        email="",
    ).only(
        "email",
        "full_name",
    )

    sent_count = 0

    for user in users:
        context = {
            "user": user,
            "movies": movies,
        }

        subject = "Your Weekly Top Movies"
        text_content = render_to_string(
            "digests/weekly_top_movies.txt",
            context,
        )
        html_content = render_to_string(
            "digests/weekly_top_movies.html",
            context,
        )

        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[user.email],
        )
        email.attach_alternative(html_content, "text/html")
        email.send(fail_silently=False)

        sent_count += 1

    return {
        "sent": sent_count,
        "movie_count": len(movies),
    }