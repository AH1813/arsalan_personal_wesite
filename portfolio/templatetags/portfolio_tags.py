"""Template tags used across the site."""

from __future__ import annotations

from django import template
from django.contrib.staticfiles import finders
from django.template.defaultfilters import date as django_date
from django.templatetags.static import static
from django.utils.html import format_html
from django.utils.safestring import SafeString

from ..i18n import current_language, language_direction, translate
from ..langtools import localize_number as _localize_number
from ..langtools import switch_language_path

register = template.Library()


@register.simple_tag
def hero_artwork() -> dict[str, str]:
    """``{"webp": url, "png": url}`` for the hero portrait cut-out.

    The cut-out is made from the owner's own photograph, so the reference's
    full-bleed portrait sits on the hero with no card, frame or baked words.
    """
    found: dict[str, str] = {}
    for name in ("img/hero-portrait.webp", "img/hero-portrait.png"):
        if finders.find(name):
            found[name.rsplit(".", 1)[1]] = static(name)
    return {"webp": found.get("webp", ""), "png": found.get("png", "")}


@register.simple_tag
def hero_scene() -> dict[str, str]:
    """``{"webp": url, "jpg": url}`` for the supplied hero artwork plate.

    The owner's artwork: the charcoal architectural backdrop with the portrait
    on the right and the gold ribbon through it. It is used as the homepage
    hero's full-bleed plate, with every word of the hero as markup on top; the
    file itself carries no interface text or icons.
    """
    found: dict[str, str] = {}
    for name in ("img/hero-scene.webp", "img/hero-scene.jpg"):
        if finders.find(name):
            found[name.rsplit(".", 1)[1]] = static(name)
    return {"webp": found.get("webp", ""), "jpg": found.get("jpg", "")}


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


@register.simple_tag
def content_attributes(obj, field: str) -> SafeString:
    """``lang``/``dir`` attributes for one localized field.

    A Persian page that falls back to English for a field marks that block as
    English, so missing translations are never presented as Persian text.
    """
    language = current_language()
    if hasattr(obj, "localized_language"):
        language = obj.localized_language(field)
    return format_html('lang="{}" dir="{}"', language, language_direction(language))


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
