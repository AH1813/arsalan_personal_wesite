"""Guards for the Persian copy of the City Market project description."""

from __future__ import annotations

import importlib

from django.apps import apps as global_apps
from django.test import TestCase

from portfolio.models import Project

migration = importlib.import_module("portfolio.migrations.0014_fix_city_market_copy")
SLUG, FIELD, OLD, NEW = migration.PROJECT_COPY[0]

ENGLISH = (
    "City Market is a Django online grocery storefront.\n\n"
    "The interface is Persian and right-to-left. It presents a product catalog "
    "with product specifications, structured for a modern shopping experience."
)
SUMMARY_FA = "فروشگاه اینترنتی سوپرمارکت با جنگو."


class CityMarketCopyTests(TestCase):
    def make_project(self, description_fa=OLD):
        return Project.objects.create(
            title="City Market",
            slug=SLUG,
            summary="A Django-based online grocery storefront with a Persian RTL interface.",
            summary_fa=SUMMARY_FA,
            description=ENGLISH,
            description_fa=description_fa,
        )

    def test_typos_are_corrected_and_the_meaning_is_kept(self):
        project = self.make_project()

        migration.forwards(global_apps, None)

        project.refresh_from_db()
        text = project.description_fa
        self.assertEqual(text, NEW)
        self.assertNotIn("اسایت", text)
        self.assertNotIn("است.کاتالوگ", text)
        self.assertIn("سایت فارسی و راست\u200cبه\u200cچپ است. کاتالوگ محصولات", text)
        self.assertIn("جنگو", text)
        # The opening sentence, the English copy and the summary are unchanged.
        self.assertTrue(text.startswith(SUMMARY_FA))
        self.assertEqual(project.description, ENGLISH)
        self.assertEqual(project.summary_fa, SUMMARY_FA)

    def test_edited_copy_is_never_rewritten(self):
        custom = "متن دلخواه من برای این پروژه."
        project = self.make_project(description_fa=custom)

        migration.forwards(global_apps, None)

        project.refresh_from_db()
        self.assertEqual(project.description_fa, custom)

    def test_other_projects_are_left_alone(self):
        other = Project.objects.create(
            title="Ledger",
            slug="ledger",
            summary="Invoicing.",
            description_fa=OLD,
        )

        migration.forwards(global_apps, None)

        other.refresh_from_db()
        self.assertEqual(other.description_fa, OLD)

    def test_reversing_restores_the_previous_text(self):
        project = self.make_project()

        migration.forwards(global_apps, None)
        migration.backwards(global_apps, None)

        project.refresh_from_db()
        self.assertEqual(project.description_fa, OLD)

    def test_persian_and_english_detail_pages(self):
        self.make_project()

        migration.forwards(global_apps, None)

        persian = self.client.get(f"/fa/projects/{SLUG}/")
        self.assertEqual(persian.status_code, 200)
        body = persian.content.decode()
        self.assertIn(NEW.split("\n\n")[1], body)
        self.assertNotIn("اسایت", body)

        english = self.client.get(f"/projects/{SLUG}/")
        self.assertEqual(english.status_code, 200)
        self.assertIn("It presents a product catalog with product specifications", english.content.decode())
