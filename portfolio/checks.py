"""Project specific system checks (run with ``manage.py check``)."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings
from django.core.checks import Error, Warning, register


@register()
def secret_key_is_production_ready(app_configs, **kwargs):
    """Refuse to run in production with a generated or placeholder key."""
    messages = []
    if not settings.DEBUG and getattr(settings, "SECRET_KEY_IS_GENERATED", False):
        messages.append(
            Error(
                "SECRET_KEY is being read from the generated local key file.",
                hint=(
                    "Set SECRET_KEY in the environment (see .env.example) before "
                    "running the site in production."
                ),
                id="portfolio.E001",
            )
        )
    return messages


@register()
def contact_email_is_configured(app_configs, **kwargs):
    messages = []
    if not getattr(settings, "CONTACT_NOTIFY_EMAIL", ""):
        messages.append(
            Warning(
                "CONTACT_NOTIFY_EMAIL is not set; contact messages are stored "
                "but no notification email is sent.",
                hint="Set CONTACT_NOTIFY_EMAIL in the environment to enable notifications.",
                id="portfolio.W001",
            )
        )
    return messages


# Hostnames that only ever work on the machine running the server.  A
# production deployment that still lists only these rejects every real visitor
# with ``400 Bad Request`` and gives no hint why.
LOCAL_HOSTNAMES = {
    "127.0.0.1",
    "localhost",
    "0.0.0.0",
    "[::1]",
    "::1",
}


@register()
def allowed_hosts_is_production_ready(app_configs, **kwargs):
    """Warn when a non-debug deployment still accepts local hostnames only."""
    if settings.DEBUG:
        return []
    hosts = [str(host).strip() for host in getattr(settings, "ALLOWED_HOSTS", [])]
    hosts = [host for host in hosts if host]
    if any(host not in LOCAL_HOSTNAMES for host in hosts):
        return []
    return [
        Warning(
            "ALLOWED_HOSTS only contains local hostnames while DEBUG is off; "
            "every request from a real visitor will be rejected with 400 Bad "
            "Request.",
            hint=(
                "Set ALLOWED_HOSTS to the public hostname(s) of the deployment, "
                "for example ALLOWED_HOSTS=arsalan.example.com,www.arsalan.example.com "
                "(comma separated, no scheme, no slash)."
            ),
            id="portfolio.W002",
        )
    ]


# Sender addresses that a real mail server refuses or marks as spam.  Django's
# default ``DEFAULT_FROM_EMAIL`` uses one of these, so a deployment that enables
# notifications but forgets to set the sender looks healthy and delivers
# nothing.
PLACEHOLDER_SENDER_MARKERS = ("@localhost", "example.com", "example.org", "example.net")


@register()
def contact_sender_address_is_usable(app_configs, **kwargs):
    """Warn when notifications are enabled with a placeholder sender address."""
    if not getattr(settings, "CONTACT_NOTIFY_EMAIL", ""):
        # ``contact_email_is_configured`` (portfolio.W001) already explains
        # that notifications are off.
        return []
    sender = str(getattr(settings, "DEFAULT_FROM_EMAIL", "")).strip()
    lowered = sender.lower()
    if sender and not any(marker in lowered for marker in PLACEHOLDER_SENDER_MARKERS):
        return []
    return [
        Warning(
            "CONTACT_NOTIFY_EMAIL is set but DEFAULT_FROM_EMAIL still looks like "
            f"a placeholder ({sender or 'empty'}); most mail servers refuse or "
            "spam-filter that sender, so notifications are not delivered.",
            hint=(
                "Set DEFAULT_FROM_EMAIL to an address your mail account is "
                "allowed to send from, for example "
                "DEFAULT_FROM_EMAIL='ARSALAN <no-reply@your-domain.com>'."
            ),
            id="portfolio.W003",
        )
    ]


@register()
def resume_pdf_is_renderable(app_configs, **kwargs):
    """The résumé PDF must never fall back to a font without Persian glyphs."""
    messages = []
    try:
        import arabic_reshaper  # noqa: F401
        import reportlab  # noqa: F401
        from bidi.algorithm import get_display  # noqa: F401
    except ImportError as exc:
        messages.append(
            Error(
                f"PDF résumé dependencies are not installed: {exc}.",
                hint="Run `pip install -r requirements.txt` to install reportlab, "
                "arabic-reshaper and python-bidi.",
                id="portfolio.E003",
            )
        )
        return messages

    font_dir = Path(__file__).resolve().parent / "fonts"
    missing = [
        name
        for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf")
        if not (font_dir / name).is_file()
    ]
    if missing:
        messages.append(
            Error(
                f"Résumé font files are missing: {', '.join(missing)}.",
                hint=(
                    "Restore the bundled Vazirmatn files in portfolio/fonts/ "
                    "(SIL OFL, see portfolio/fonts/OFL.txt)."
                ),
                id="portfolio.E004",
            )
        )
    return messages


@register()
def languages_are_supported(app_configs, **kwargs):
    from .i18n import SUPPORTED_LANGUAGES

    configured = [code for code, _label in settings.LANGUAGES]
    missing = [code for code in configured if code not in SUPPORTED_LANGUAGES]
    if missing:
        return [
            Error(
                f"LANGUAGES contains codes without an interface catalogue: {missing}.",
                hint="Add the language to portfolio/i18n.py or remove it from LANGUAGES.",
                id="portfolio.E002",
            )
        ]
    return []
