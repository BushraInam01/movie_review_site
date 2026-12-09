# Movie Review & Watchlist Site

A Django-based movie review and watchlist platform where users can explore movies, manage their watchlists, rate and review movies, and receive personalized movie recommendations.

The project integrates The Movie Database (TMDB) API for movie data and uses collaborative filtering to generate recommendations based on user ratings. It also includes a scheduled weekly top-rated movies email digest powered by Celery and Redis.

## Features

### User Authentication
- Custom email-based user authentication.
- User registration, login, and logout.
- Password reset functionality.
- Secure password validation.

### Movie Database
- Browse movies and movie details.
- Movie genres and cast information.
- TMDB API integration.
- Django management commands to import movie data.

### Watchlist & Watched History
- Add movies to a personal watchlist.
- Mark movies as watched.
- View watched movie history.
- Manage personal watchlist entries.

### Ratings & Reviews
- Submit star ratings for movies.
- Write, edit, and delete personal reviews.
- One review per user per movie.
- Display average movie ratings and review counts.
- Paginated movie reviews.

### Movie Recommendations
- Collaborative filtering implemented using Python.
- Pearson correlation for calculating user similarity.
- Weighted rating predictions based on similar users.
- Popular-movie recommendations as a fallback when rating activity is insufficient.
- Excludes movies already reviewed or present in the user's watchlist from recommendations.

### Weekly Email Digest
- Identify highest-rated movies using Django ORM aggregations.
- Calculate average ratings and review counts.
- Send digest emails to active users who have enabled the preference.
- Allow users to manage their digest preference from account settings.
- Provide a signed, time-limited unsubscribe link in digest emails.
- Track individual user deliveries and prevent normal task reruns from resending successful deliveries.
- Record failed deliveries and allow them to be retried on subsequent task runs.
- Schedule automatic execution every Monday at 9:00 AM.
- Rankings are based on all available user reviews, not only reviews submitted during the current week.

## Technologies Used

- Python
- Django
- SQLite
- PostgreSQL
- Django Templates
- Bootstrap 5
- django-crispy-forms
- TMDB API
- Celery
- Redis
- HTML and CSS
- JavaScript
- Git and GitHub
- GitHub Actions

## Project Structure

```text
movie_review_site/
│
├── accounts/
│   ├── migrations/
│   ├── admin.py
│   ├── forms.py
│   ├── managers.py
│   ├── models.py
│   ├── tokens.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
│
├── config/
│   ├── celery.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
│
├── core/
├── digests/
│   ├── migrations/
│   ├── models.py
│   ├── tasks.py
│   └── tests.py
│
├── movies/
│   ├── management/
│   │   └── commands/
│   └── services/
│
├── recommendations/
├── reviews/
├── watchlist/
│
├── static/
│   ├── css/
│   └── js/
│
├── templates/
├── .github/
│   └── workflows/
│       └── django.yml
├── .env.example
├── .gitignore
├── manage.py
└── requirements.txt
```

## Installation and Setup

These instructions use Ubuntu or WSL.

### 1. Clone the repository

```bash
git clone https://github.com/BushraInam01/movie_review_site.git
cd movie_review_site
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Install and start Redis

```bash
sudo apt update
sudo apt install redis-server
sudo service redis-server start
```

Verify Redis:

```bash
redis-cli ping
```

Expected output:

```text
PONG
```

### 5. Configure environment variables

Create a local `.env` file from the example:

```bash
cp .env.example .env
```

Open `.env` and configure the required values:

```env
DJANGO_SECRET_KEY=your-secure-secret-key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

DATABASE_URL=

TMDB_API_READ_ACCESS_TOKEN=your-tmdb-read-access-token

CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1

DJANGO_EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DEFAULT_FROM_EMAIL=noreply@moviereview.local

SITE_URL=http://127.0.0.1:8000
```

The `.env` file contains local configuration and secrets. It must never be committed to Git.

For local development, use `DJANGO_DEBUG=True`. The example environment file may use safer defaults, so review the value when configuring your local environment.

Leave `DATABASE_URL` empty for local development. The project will automatically use its default SQLite database.

### 6. Configure TMDB API

1. Create an account on [The Movie Database (TMDB)](https://www.themoviedb.org/).
2. Generate an API Read Access Token from your TMDB account settings.
3. Add the token to `.env`:

```env
TMDB_API_READ_ACCESS_TOKEN=your-tmdb-read-access-token
```

### 7. Apply database migrations

```bash
python manage.py migrate
```

### 8. Create an administrator account

```bash
python manage.py createsuperuser
```

### 9. Import movie data

The project provides three Django management commands:

```bash
python manage.py import_tmdb_genres
python manage.py import_tmdb_movies
python manage.py import_tmdb_credits
```

Run them in the order shown above to import genres, movies, and movie credits from TMDB.

### 10. Run the development server

```bash
python manage.py runserver
```

Open:

http://127.0.0.1:8000/

Django admin:

http://127.0.0.1:8000/admin/

## Production Database Configuration

The project supports PostgreSQL for production deployments while keeping SQLite as the default database for local development.

The database is selected through the `DATABASE_URL` environment variable.

### PostgreSQL Configuration

1. Create a PostgreSQL database using your hosting provider.
2. Obtain the PostgreSQL connection URL from your provider.
3. Set the `DATABASE_URL` environment variable in the production environment:

```env
DATABASE_URL=postgresql://db_user:db_password@db_host:5432/movie_review
```

Replace the example username, password, host, port, and database name with the actual values provided by your database provider.

The project uses `dj-database-url` to parse the database URL and `psycopg` as the PostgreSQL database driver. Both dependencies are installed through `requirements.txt`.

When `DATABASE_URL` is configured, Django uses PostgreSQL. When it is empty or not configured, Django uses the local SQLite database.

Run database migrations after configuring the production database:

```bash
python manage.py migrate
```

The Django application, Celery worker, and Celery Beat use the same Django database settings. Configure the same `DATABASE_URL` in the environment of each production process so they share the same database.

Keep production database credentials private. Never commit the production `DATABASE_URL` or database password to Git.

## Static Files

Custom CSS and JavaScript files are stored in the project's `static/` directory.

The Django settings configure this directory through `STATICFILES_DIRS`.

To verify that Django can discover the custom assets:

```bash
python manage.py findstatic css/style.css
python manage.py findstatic js/theme.js
```

To collect static files:

```bash
python manage.py collectstatic --noinput
```

Collected files are stored in the configured `STATIC_ROOT` directory. In production, configure your web server or static-file hosting to serve these collected files.

## Celery and Weekly Email Digest

The weekly digest uses Celery with Redis. Keep Redis, the Celery worker, and Celery Beat running for scheduled execution.

### 1. Start Redis

```bash
sudo service redis-server start
```

### 2. Start the Celery worker

Open a separate terminal, activate the virtual environment, navigate to the project directory, and run:

```bash
celery -A config worker --loglevel=info
```

### 3. Start Celery Beat

Open another terminal and run:

```bash
celery -A config beat --loglevel=info
```

The configured schedule runs the weekly top-rated movies digest every Monday at 9:00 AM in the `Asia/Karachi` timezone.

### Email Configuration

For local development, the console email backend prints generated emails in the terminal.

For actual email delivery, configure an SMTP provider in `.env`:

```env
DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend

EMAIL_HOST=your-smtp-host
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
EMAIL_HOST_USER=your-email-address
EMAIL_HOST_PASSWORD=your-email-password

DEFAULT_FROM_EMAIL=your-email-address
```

Use SMTP credentials from your email provider. Never commit real credentials to the repository.

### Digest Preferences and Unsubscribe

- Users can manage their weekly digest preference from the account's Digest Preferences page.
- Only active users who have enabled the preference are included in digest delivery.
- Digest emails contain a signed, time-limited unsubscribe link.
- Unsubscribe requests require confirmation through the email link.
- Delivery records track each user's digest status and delivery attempts.
- Failed deliveries are automatically retried using Celery retries, with increasing delays between attempts.
- Each delivery allows a maximum of four attempts (one initial attempt and up to three retries).
- Automatic retries retain the original digest period, preventing a failed delivery from being treated as a new week's digest.
- Delivery claims use atomic database updates to prevent overlapping workers from claiming the same delivery simultaneously.
- Deliveries stuck in processing for more than 15 minutes can be reclaimed.
- Failed deliveries are abandoned after the seven-day retry window expires or when the maximum number of attempts is exhausted.
- A delivery that reaches the maximum attempts while still processing is abandoned after its processing timeout is detected by the cleanup task.

`SITE_URL` must contain the site's base URL so unsubscribe links point to the correct application address. For local development, the default can be `http://127.0.0.1:8000`. Before deployment, set `SITE_URL` to the actual production domain, including `https://`. Never use localhost as the production site URL.

## Running Tests

Run the complete test suite:

```bash
python manage.py test
```

Check Django configuration:

```bash
python manage.py check
```

Check for missing migrations:

```bash
python manage.py makemigrations --check --dry-run
```

Verify custom static assets:

```bash
python manage.py findstatic css/style.css
python manage.py findstatic js/theme.js
```

## Continuous Integration

The project includes a GitHub Actions workflow at:

`.github/workflows/django.yml`

The workflow runs on pushes and pull requests targeting the `main` branch.

It performs the following checks:

- Installs project dependencies.
- Runs Django system checks.
- Checks for missing migrations.
- Verifies custom CSS and JavaScript discovery.
- Collects static files.
- Runs the automated test suite.

## Security and Deployment Notes

- Keep `DEBUG=False` in production.
- Use a strong, private Django secret key.
- Configure production `ALLOWED_HOSTS`.
- Serve the application over HTTPS.
- Use secure session and CSRF cookies.
- Configure HSTS only when the production domain is permanently HTTPS-enabled.
- Configure a production database and email service before deployment.
- Set `SITE_URL` to the deployed application's base URL.
- Keep API tokens and SMTP credentials outside version control.

The default project configuration is intended for local development. Production deployment requires appropriate infrastructure and environment configuration.

## Learning Objectives

This project demonstrates practical use of:

- Django custom user models and authentication.
- Django ORM relationships, including many-to-many relationships and through models.
- Database aggregation using `Avg` and `Count`.
- Django class-based views and forms.
- django-crispy-forms.
- External API integration.
- Custom Django management commands.
- Manual collaborative filtering and Pearson correlation.
- Background processing using Celery.
- Scheduled tasks using Celery Beat.
- Redis as a message broker and result backend.
- Automated testing and application security.
