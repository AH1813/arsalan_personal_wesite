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
