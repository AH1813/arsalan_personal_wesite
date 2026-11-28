"""URL helpers for the language switcher and hreflang links."""

from __future__ import annotations

from django.conf import settings
from django.utils.translation import get_language

from .i18n import (
    DEFAULT_LANGUAGE,
    LANGUAGE_LABELS,
    SUPPORTED_LANGUAGES,
    current_language,
    normalize_language,
)

PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def localize_number(value, language: str | None = None) -> str:
    """Render digits in Persian when the active language is Persian."""
    lang = normalize_language(language or current_language())
    if lang == "fa":
        return "".join(
            PERSIAN_DIGITS[int(char)] if char.isdigit() else char for char in str(value)
        )
    return str(value)


def _strip_language(path: str, lang: str) -> str:
    """Remove a ``/<lang>`` prefix from ``path`` (``/fa/blog/`` → ``/blog/``)."""
    if lang == settings.LANGUAGE_CODE:
        return path
    if path == f"/{lang}":
        return "/"
    prefix = f"/{lang}/"
    if path.startswith(prefix):
        return path[len(lang) + 1 :]
    return path


def switch_language_path(request, language: str) -> str:
    """Path of the current page in ``language``, keeping the query string."""
    language = normalize_language(language)
    current = normalize_language(
        getattr(request, "LANGUAGE_CODE", None) or get_language() or DEFAULT_LANGUAGE
    )
    path = request.path_info or "/"
    base = _strip_language(path, current)
    if not base.startswith("/"):
        base = f"/{base}"

    if language == settings.LANGUAGE_CODE:
        target = base
    elif base == "/":
        target = f"/{language}/"
    else:
        target = f"/{language}{base}"

    query = request.META.get("QUERY_STRING")
    return f"{target}?{query}" if query else target


def language_alternates(request) -> list[dict[str, str]]:
    """Data for ``<link rel="alternate" hreflang="…">`` tags plus the switcher."""
    current = normalize_language(
        getattr(request, "LANGUAGE_CODE", None) or get_language() or DEFAULT_LANGUAGE
    )
    alternates = []
    for code in SUPPORTED_LANGUAGES:
        path = switch_language_path(request, code)
        alternates.append(
            {
                "code": code,
                "label": LANGUAGE_LABELS.get(code, code),
                "short": code.upper(),
                "url": path,
                "absolute_url": request.build_absolute_uri(path),
                "is_current": code == current,
            }
        )
    return alternates
