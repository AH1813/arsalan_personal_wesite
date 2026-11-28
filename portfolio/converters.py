"""URL converters.

Persian slugs are generated with ``slugify(..., allow_unicode=True)``, but
Django's built-in ``<slug:...>`` converter only matches ASCII.  This converter
accepts the same characters the models store, so a Persian slug both reverses
and resolves correctly.
"""

from __future__ import annotations


class UnicodeSlugConverter:
    regex = r"[-\w]+"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value
