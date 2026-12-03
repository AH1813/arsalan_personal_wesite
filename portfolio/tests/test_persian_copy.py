"""Guards for Persian copy quality and localisation of dynamic values."""

from __future__ import annotations

import importlib
import re
from io import StringIO

from django.apps import apps as global_apps
from django.core.management import call_command
from django.test import TestCase
from django.utils import translation

from portfolio.i18n import CATALOG
from portfolio.models import SiteSettings, Tag

migration = importlib.import_module("portfolio.migrations.0011_persian_copy_polish")

# Technology names, the brand and format placeholders stay in Latin script.
ALLOWED_LATIN = {
    "ARSALAN",
    "CSS",
    "DevOps",
    "Django",
    "HTML",
    "JavaScript",
    "OpenCV",
    "PostgreSQL",
    "REST",
    "X",
    "code",
    "count",
    "language",
    "minutes",
    "name",
    "number",  # format placeholder, not visible text
    "page",  # format placeholder, not visible text
    "total",  # format placeholder, not visible text
    "you@example.com",
}


class PersianCatalogueTests(TestCase):
    def test_no_untranslated_latin_words(self):
        found = set()
        for key, value in CATALOG["fa"].items():
            for token in re.findall(r"[A-Za-z][A-Za-z0-9@._+&-]*", value):
                if token not in ALLOWED_LATIN:
                    found.add((key, token))
        self.assertEqual(found, set(), "Persian copy contains untranslated words")

    def test_no_ascii_digits_or_latin_punctuation(self):
        problems = {
            key: value
            for key, value in CATALOG["fa"].items()
            if re.search(r"[0-9?!,;]", value) or "  " in value
        }
        self.assertEqual(problems, {})


class PersianRenderingTests(TestCase):
    def test_persian_journal_localises_reading_time_and_tag_names(self):
        call_command("seed_demo", stdout=StringIO())
        body = self.client.get("/fa/journal/").content.decode()
        self.assertIn("دقیقه مطالعه", body)
        self.assertNotRegex(body, r"[0-9]\s*دقیقه")
        self.assertIn("طراحی", body)
        self.assertNotIn("Writing", body)


class PlaceholderDetectionTests(TestCase):
    def test_rewritten_persian_placeholder_is_still_detected(self):
        site = SiteSettings.load()
        with translation.override("fa"):
            self.assertTrue(site.biography_is_placeholder)
            self.assertIn("زندگی‌نامه", site.display_biography)
        site.biography_fa = "متن واقعی زندگی‌نامه."
        site.save()
        with translation.override("fa"):
            self.assertFalse(site.biography_is_placeholder)


class PersianCopyMigrationTests(TestCase):
    def test_edited_copy_is_never_replaced(self):
        site = SiteSettings.load()
        site.hero_lead_fa = "متن دلخواه من."
        site.footer_note_fa = migration.SITE_COPY[3][1]
        site.save()

        migration.forwards(global_apps, None)

        site.refresh_from_db()
        self.assertEqual(site.hero_lead_fa, "متن دلخواه من.")
        # A field still holding the old default is refreshed.
        self.assertEqual(site.footer_note_fa, migration.SITE_COPY[3][2])

    def test_tag_translations_fill_blanks_only(self):
        Tag.objects.create(name="Design", slug="design")
        Tag.objects.create(name="Custom", slug="custom", name_fa="دلخواه")

        migration.forwards(global_apps, None)

        self.assertEqual(Tag.objects.get(slug="design").name_fa, "طراحی")
        self.assertEqual(Tag.objects.get(slug="custom").name_fa, "دلخواه")
