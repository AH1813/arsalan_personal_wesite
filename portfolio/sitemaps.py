"""Bilingual XML sitemap.

Written explicitly (instead of relying on the sitemap framework's i18n mode) so
the alternates are deterministic and every URL is generated under the correct
language prefix.
"""

from __future__ import annotations

from datetime import timezone as dt_timezone

from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils.translation import override
from xml.sax.saxutils import escape

from .models import Article, Project


def _path(name: str, lang: str, **kwargs) -> str:
    with override(lang):
        return reverse(name, kwargs=kwargs or None)


def _entries() -> list[dict]:
    """Static pages plus every published project and article."""
    entries: list[dict] = [
        {"name": "home", "changefreq": "weekly", "priority": "1.0", "lastmod": None},
        {"name": "about", "changefreq": "monthly", "priority": "0.8", "lastmod": None},
        {"name": "resume", "changefreq": "monthly", "priority": "0.8", "lastmod": None},
        {"name": "project_list", "changefreq": "weekly", "priority": "0.9", "lastmod": None},
        {"name": "blog_list", "changefreq": "weekly", "priority": "0.9", "lastmod": None},
        {"name": "contact", "changefreq": "yearly", "priority": "0.7", "lastmod": None},
    ]

    for project in Project.objects.published().only("slug", "updated_at"):
        entries.append(
            {
                "name": "project_detail",
                "kwargs": {"slug": project.slug},
                "changefreq": "monthly",
                "priority": "0.7",
                "lastmod": project.updated_at,
            }
        )

    for article in Article.objects.published().only("slug", "updated_at"):
        entries.append(
            {
                "name": "article_detail",
                "kwargs": {"slug": article.slug},
                "changefreq": "monthly",
                "priority": "0.6",
                "lastmod": article.updated_at,
            }
        )

    return entries


def render_sitemap(request) -> HttpResponse:
    languages = [code for code, _label in settings.LANGUAGES]
    default_language = settings.LANGUAGE_CODE
    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
        'xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]

    for entry in _entries():
        kwargs = entry.get("kwargs", {})
        alternates = []
        for lang in languages:
            try:
                alternates.append((lang, _path(entry["name"], lang, **kwargs)))
            except Exception:  # pragma: no cover - defensive
                continue

        for lang, path in alternates:
            absolute = request.build_absolute_uri(path)
            parts.append("<url>")
            parts.append(f"<loc>{escape(absolute)}</loc>")
            if entry["lastmod"]:
                parts.append(
                    f"<lastmod>{entry['lastmod'].astimezone(dt_timezone.utc).date().isoformat()}</lastmod>"
                )
            parts.append(f"<changefreq>{entry['changefreq']}</changefreq>")
            parts.append(f"<priority>{entry['priority']}</priority>")
            for alt_lang, alt_path in alternates:
                parts.append(
                    f'<xhtml:link rel="alternate" hreflang="{alt_lang}" '
                    f'href="{escape(request.build_absolute_uri(alt_path))}"/>'
                )
            if lang == default_language:
                default_path = path
                parts.append(
                    f'<xhtml:link rel="alternate" hreflang="x-default" '
                    f'href="{escape(request.build_absolute_uri(default_path))}"/>'
                )
            parts.append("</url>")

    parts.append("</urlset>")
    return HttpResponse("\n".join(parts), content_type="application/xml; charset=utf-8")
