"""Template context shared by every page."""

from __future__ import annotations

from django.conf import settings
from django.db.utils import OperationalError, ProgrammingError
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.translation import get_language

from .i18n import LANGUAGE_LABELS, SUPPORTED_LANGUAGES, language_direction, normalize_language
from .langtools import language_alternates
from .models import SiteSettings


def _nav_items() -> list[dict[str, str]]:
    """Navigation is generated from the URLconf so links can never go stale."""
    definitions = [
        ("nav.home", "home"),
        ("nav.about", "about"),
        ("nav.resume", "resume"),
        ("nav.projects", "project_list"),
        ("nav.blog", "blog_list"),
        ("nav.contact", "contact"),
    ]
    items = []
    for label_key, url_name in definitions:
        try:
            url = reverse(url_name)
        except NoReverseMatch:  # pragma: no cover - defensive
            continue
        items.append({"label_key": label_key, "url": url, "name": url_name})
    return items


def site_context(request):
    try:
        site = SiteSettings.load()
    except (OperationalError, ProgrammingError):
        site = SiteSettings()

    try:
        social_links = list(site.social_links.filter(is_visible=True)) if site.pk else []
    except (OperationalError, ProgrammingError):
        social_links = []

    language = normalize_language(
        getattr(request, "LANGUAGE_CODE", None) or get_language() or settings.LANGUAGE_CODE
    )

    # Which navigation entry should look active for the current view.
    section_map = {
        "home": "home",
        "about": "about",
        "resume": "resume",
        "resume_pdf": "resume",
        "project_list": "project_list",
        "project_detail": "project_list",
        "blog_list": "blog_list",
        "article_detail": "blog_list",
        "contact": "contact",
    }
    resolver_match = getattr(request, "resolver_match", None) if request else None
    active_section = section_map.get(getattr(resolver_match, "url_name", ""), "")

    # A rejected Host header raises DisallowedHost; the 400 page must still be
    # able to render, so building absolute URLs here can never be fatal.
    try:
        alternates = language_alternates(request) if request else []
    except Exception:  # pragma: no cover - defensive
        alternates = []

    try:
        canonical = request.build_absolute_uri(request.path) if request else ""
        absolute_host = f"{request.scheme}://{request.get_host()}" if request else ""
    except Exception:  # pragma: no cover - defensive
        canonical = ""
        absolute_host = ""

    return {
        "site": site,
        "social_links": social_links,
        "nav_items": _nav_items(),
        "active_section": active_section,
        "current_language": language,
        "is_rtl": language_direction(language) == "rtl",
        "language_direction": language_direction(language),
        "supported_languages": [
            {"code": code, "label": LANGUAGE_LABELS.get(code, code)} for code in SUPPORTED_LANGUAGES
        ],
        "language_alternates": alternates,
        "canonical_url": canonical,
        "absolute_host": absolute_host,
        "current_year": timezone.now().year,
    }
