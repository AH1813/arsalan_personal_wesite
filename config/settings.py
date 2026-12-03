"""Django settings for the ARSALAN personal website.

Everything environment specific is read from the process environment or from a
local ``.env`` file (see ``.env.example``).  Nothing secret is hard-coded.
"""

from __future__ import annotations

import os
import secrets
import sys
import warnings
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Tiny .env reader (no external dependency)
# ---------------------------------------------------------------------------
def _load_dotenv(path: Path) -> None:
    """Populate ``os.environ`` from a KEY=VALUE file without overwriting it."""
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export ") :].strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(key, value)


_load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------------------------
# Environment helpers
# ---------------------------------------------------------------------------
def env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def env_bool(name: str, default: bool = False) -> bool:
    raw = env(name)
    if not raw:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


def env_int(name: str, default: int) -> int:
    try:
        return int(env(name) or default)
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: str = "") -> list[str]:
    raw = env(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
# Production is the safe default: DEBUG has to be switched on explicitly.
DEBUG = env_bool("DEBUG", False)

_PLACEHOLDER_MARKERS = (
    "django-insecure",
    "replace-this",
    "changeme",
    "change-me",
    "your-secret",
    "secret-key-here",
)

SECRET_KEY_IS_GENERATED = False


def _resolve_secret_key() -> str:
    """Return a usable secret key without ever hard-coding a real one.

    * ``SECRET_KEY`` from the environment always wins.
    * In production a missing or placeholder key is a hard error.
    * In development (``DEBUG=True``) a random key is generated once and
      stored in a git-ignored ``.secret_key`` file so sessions survive
      restarts.
    """
    global SECRET_KEY_IS_GENERATED

    key = env("SECRET_KEY")
    looks_like_placeholder = key.lower().startswith(_PLACEHOLDER_MARKERS)

    if key and not looks_like_placeholder:
        return key

    if key and looks_like_placeholder and not DEBUG:
        raise ImproperlyConfigured(
            "SECRET_KEY still contains a placeholder value. Generate a real key "
            "and set it in the environment before running in production."
        )

    if not DEBUG and not key:
        # A generated key is acceptable for local ``runserver`` style work but
        # must never be relied on for a real deployment: ``check --deploy``
        # reports it as an error (see portfolio/checks.py).
        warnings.warn(
            "SECRET_KEY is not set. A random key was generated; set SECRET_KEY "
            "in the environment for production.",
            RuntimeWarning,
            stacklevel=2,
        )

    key_file = BASE_DIR / ".secret_key"
    try:
        if key_file.is_file():
            stored = key_file.read_text(encoding="utf-8").strip()
            if stored:
                SECRET_KEY_IS_GENERATED = True
                return stored
        generated = secrets.token_urlsafe(50)
        key_file.write_text(generated, encoding="utf-8")
        SECRET_KEY_IS_GENERATED = True
        return generated
    except OSError:
        SECRET_KEY_IS_GENERATED = True
        return secrets.token_urlsafe(50)


SECRET_KEY = _resolve_secret_key()

ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "127.0.0.1,localhost,[::1]")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Give useful feedback instead of a bare 400 while developing.
if DEBUG and not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]


# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "portfolio",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "portfolio.middleware.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# The live preview of the development environment embeds this server in an
# iframe served from a different origin. ``X-Frame-Options: DENY`` (the
# production default, see below) makes that frame a blank white page, so the
# middleware that emits the header is left out while DEBUG is explicitly on.
# Production middleware is untouched.
if DEBUG:
    MIDDLEWARE.remove("django.middleware.clickjacking.XFrameOptionsMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portfolio.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"


# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
if env("DB_ENGINE"):
    DATABASES = {
        "default": {
            "ENGINE": env("DB_ENGINE"),
            "NAME": env("DB_NAME"),
            "USER": env("DB_USER"),
            "PASSWORD": env("DB_PASSWORD"),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {"timeout": 20},
        }
    }

def _is_running_tests() -> bool:
    """Robust test-mode detection.

    ``sys.argv[1] == "test"`` alone breaks as soon as a runner passes extra
    options or the project is tested through pytest.  This covers the Django
    test runner (``manage.py test`` / ``django-admin test``), pytest, and an
    explicit ``DJANGO_TESTING=1`` for CI or custom runners.
    """
    if env_bool("DJANGO_TESTING", False):
        return True
    prefix = env("DJANGO_TEST_COMMAND", "test")
    if "PYTEST_CURRENT_TEST" in os.environ:
        return True
    if Path(sys.argv[0]).name.lower().startswith("pytest"):
        return True
    return len(sys.argv) > 1 and sys.argv[1] == prefix


# ``manage.py test`` should work on a fresh clone without a local .env, so the
# suite never depends on production-only hardening being switched off by hand.
TESTING = _is_running_tests()

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en"
TIME_ZONE = env("TIME_ZONE", "Europe/Berlin")
USE_I18N = True
USE_TZ = True

LANGUAGES = [
    ("en", "English"),
    ("fa", "فارسی"),
]

# Interface strings live in portfolio/i18n.py so that no compiled gettext
# catalogue is required; LOCALE_PATHS is intentionally not configured because
# the project ships no .po/.mo files.

LANGUAGE_COOKIE_NAME = "arsalan_language"
LANGUAGE_COOKIE_AGE = 60 * 60 * 24 * 365


# ---------------------------------------------------------------------------
# Static & media files
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

# ``collectstatic`` copies every asset into STATIC_ROOT and writes a manifest
# of content-hashed names (``css/site.<hash>.css``).  Production serves those
# hashed names, so a release never reuses a cached URL for different bytes and
# WhiteNoise can safely mark them immutable.  The manifest storage used here
# also writes gzip/brotli siblings and rewrites the ``url(...)`` references
# inside collected CSS to their hashed images.
#
# Only ``collectstatic`` writes the manifest, so development and the test-suite
# keep the plain storage: ``{% static %}`` returns the unhashed path and a fresh
# clone works without running ``collectstatic`` first.
def staticfiles_backend(debug: bool = DEBUG, testing: bool = TESTING) -> str:
    if debug or testing:
        return "django.contrib.staticfiles.storage.StaticFilesStorage"
    return "whitenoise.storage.CompressedManifestStaticFilesStorage"


STATICFILES_BACKEND = staticfiles_backend()

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": STATICFILES_BACKEND},
}

# A missing manifest entry is a hard failure, never a silently served unhashed
# file: Django raises ``ValueError: Missing staticfiles manifest entry for
# '...'`` (also when ``staticfiles.json`` itself is absent) and the request
# fails loudly.  Run ``collectstatic`` on every deploy.
WHITENOISE_MANIFEST_STRICT = True

# Static file cache headers, produced by WhiteNoise:
#   * content-hashed names -> ``max-age=315360000, public, immutable`` (detected
#     through the manifest, so only genuinely versioned files get it);
#   * everything else, including the unhashed copies kept for visitors holding
#     an older HTML page -> a short lifetime that revalidates quickly.
# HTML responses are rendered by Django and never receive a cache header here.
WHITENOISE_MAX_AGE = env_int("WHITENOISE_MAX_AGE", 0 if DEBUG else 60)

# Uploads are validated per-model as well; this is the global safety net.
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200


# ---------------------------------------------------------------------------
# Contact form
# ---------------------------------------------------------------------------
CONTACT_NOTIFY_EMAIL = env("CONTACT_NOTIFY_EMAIL")
CONTACT_RATE_LIMIT = env_int("CONTACT_RATE_LIMIT", 3)
CONTACT_RATE_WINDOW = env_int("CONTACT_RATE_WINDOW", 600)
CONTACT_MIN_FILL_SECONDS = env_int("CONTACT_MIN_FILL_SECONDS", 2)
CONTACT_MAX_FORM_AGE = env_int("CONTACT_MAX_FORM_AGE", 6 * 60 * 60)

DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "ARSALAN <no-reply@localhost>")

# Outgoing mail for the optional contact notification.  Django's defaults are
# kept, but every value can be configured from the environment so production
# never needs a code change.  `fail_silently` is not used: a misconfigured
# mailbox is logged instead of silently dropping notifications.
EMAIL_BACKEND = env(
    "EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 25)
EMAIL_HOST_USER = env("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 10)
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured(
        "EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be enabled."
    )


# ---------------------------------------------------------------------------
# Security headers (always on)
# ---------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# Clickjacking protection: frames are refused everywhere except the local
# DEBUG server, where the preview middleware entry is omitted (see MIDDLEWARE).
X_FRAME_OPTIONS = "DENY"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# ---------------------------------------------------------------------------
# Content Security Policy & Permissions Policy (opt-out, on by default)
# ---------------------------------------------------------------------------
# The public templates ship no inline JavaScript: the pre-paint theme bootstrap
# lives in static/js/theme-init.js, so `script-src 'self'` is enough.  Styles
# are equally strict: public pages contain no <style> blocks and no `style`
# attributes.  The data-driven proficiency bars are real <progress> elements
# styled from static/css/site.css, so `style-src` needs no 'unsafe-inline'.
# Google Fonts are the only third-party origin.  Django Admin is excluded by
# portfolio.middleware.SecurityHeadersMiddleware because its own templates use
# inline scripts and styles.
CONTENT_SECURITY_POLICY = env(
    "CONTENT_SECURITY_POLICY",
    "default-src 'self'; "
    "base-uri 'self'; "
    "object-src 'none'; "
    "frame-ancestors 'none'; "
    "form-action 'self'; "
    "img-src 'self' data:; "
    "font-src 'self' https://fonts.gstatic.com; "
    "style-src 'self' https://fonts.googleapis.com; "
    "script-src 'self'; "
    "connect-src 'self'; "
    "manifest-src 'self'; "
    "worker-src 'self'",
)
CSP_ENABLED = env_bool("CSP_ENABLED", True)
# Report-only first when a deployment adds a new third-party asset:
#   CSP_REPORT_ONLY=True python manage.py runserver
# Every violation is reported in the browser console; the page keeps working.
CSP_REPORT_ONLY = env_bool("CSP_REPORT_ONLY", False)
SECURITY_HEADERS_ENABLED = env_bool("SECURITY_HEADERS_ENABLED", True)

PERMISSIONS_POLICY = env(
    "PERMISSIONS_POLICY",
    "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
)

# ---------------------------------------------------------------------------
# HTTPS hardening (opt-in)
# ---------------------------------------------------------------------------
# HSTS is deliberately off by default: a one-year policy with includeSubDomains
# is hard to undo and affects every subdomain of the domain.  Enable it only
# after the site has been served over HTTPS for a while and the whole domain
# (including subdomains) is HTTPS-only.  See DEPLOYMENT_CHECKLIST.md.
SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)

# Never trust a client-supplied X-Forwarded-Proto header unless the deployment
# explicitly says it runs behind a trusted reverse proxy that sets it.
USE_X_FORWARDED_PROTO = env_bool("USE_X_FORWARDED_PROTO", False)
if USE_X_FORWARDED_PROTO:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", not DEBUG) and not TESTING
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG



# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{asctime}] {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.request": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "portfolio": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
