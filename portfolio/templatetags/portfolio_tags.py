"""Template tags used across the site."""

from __future__ import annotations

from django import template
from django.contrib.staticfiles import finders
from django.template.defaultfilters import date as django_date
from django.templatetags.static import static

from ..i18n import current_language, translate
from ..langtools import localize_number as _localize_number
from ..langtools import switch_language_path

register = template.Library()

# The owner's portrait is dropped into ``static/images/`` under any of these
# names. Nothing is generated or substituted when it is absent.
PORTRAIT_CANDIDATES = (
    "images/profile.jpg",
    "images/profile.jpeg",
    "images/profile.png",
    "images/profile.webp",
    "images/profile.avif",
    "images/portrait.jpg",
    "images/portrait.jpeg",
    "images/portrait.png",
    "images/portrait.webp",
    "img/profile.jpg",
    "img/profile.png",
    "img/profile.webp",
)


# A transparent cut-out of the same portrait, produced from ``profile.jpg``
# without ever touching the original. When it is absent the hero falls back to
# the original photograph.
CUTOUT_CANDIDATES = (
    "img/profile-cutout.webp",
    "img/profile-cutout.png",
)


@register.simple_tag
def hero_artwork() -> dict[str, str]:
    """``{"webp": url, "png": url}`` for the hero artwork plate.

    The plate is the supplied reference banner with its baked-in words,
    navigation, buttons and icons removed, so the hero's copy stays real HTML.
    """
    found: dict[str, str] = {}
    for name in ("img/hero-artwork.webp", "img/hero-artwork.png"):
        if finders.find(name):
            found[name.rsplit(".", 1)[1]] = static(name)
    return {"webp": found.get("webp", ""), "png": found.get("png", "")}


@register.simple_tag
def hero_cutout() -> dict[str, str]:
    """``{"webp": url, "png": url}`` for the transparent portrait, or empty URLs."""
    found: dict[str, str] = {}
    for name in CUTOUT_CANDIDATES:
        if finders.find(name):
            found[name.rsplit(".", 1)[1]] = static(name)
    fallback = found.get("png") or found.get("webp", "")
    return {"webp": found.get("webp", fallback), "png": fallback}


@register.simple_tag
def hero_portrait() -> str:
    """URL of the real portrait in static files, or ``""`` when it is missing.

    Looking the file up through the static-file finders means the hero starts
    showing the portrait the moment it is added — no template change needed.
    """
    for name in PORTRAIT_CANDIDATES:
        if finders.find(name):
            return static(name)
    return ""


@register.simple_tag(takes_context=True)
def t(context, key: str, **kwargs) -> str:
    """Translate an interface string for the active language.

    ``{% t "common.reading_time" minutes=article.reading_minutes %}``
    """
    return translate(key, current_language(), **kwargs)


@register.simple_tag(takes_context=True)
def switch_lang_url(context, language: str) -> str:
    """URL of the current page in another language."""
    request = context.get("request")
    if request is None:  # pragma: no cover - defensive
        return "/"
    return switch_language_path(request, language)


@register.simple_tag(takes_context=True)
def query_string(context, **kwargs) -> str:
    """Rebuild the query string, replacing the given keys.

    Keeps active filters when paginating: ``{% query_string page=2 %}``.
    """
    request = context.get("request")
    params = request.GET.copy() if request else {}
    for key, value in kwargs.items():
        if value in (None, ""):
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode() if hasattr(params, "urlencode") else ""
    if encoded:
        return f"?{encoded}"
    # An empty ``href=""`` resolves to the current URL *including* its query
    # string, so a "clear filters" link rendered on a filtered page would keep
    # the filter. Fall back to the bare path instead.
    return request.path if request is not None else "/"


@register.filter
def localize_number(value, language: str | None = None) -> str:
    """Render digits in Persian when the active language is Persian."""
    return _localize_number(value, language)


@register.filter
def ldate(value, arg: str = "M j, Y") -> str:
    """Date formatted for the active language (numeric dates in Persian)."""
    if not value:
        return ""
    lang = current_language()
    fmt = "Y/m/d" if lang == "fa" else arg
    try:
        text = django_date(value, fmt)
    except (AttributeError, TypeError, ValueError):  # pragma: no cover - defensive
        return str(value)
    return localize_number(text, lang)
