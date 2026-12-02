"""Tests for the journey seeding data migration."""

from __future__ import annotations

import importlib

from django.apps import apps as global_apps
from django.test import TestCase

from portfolio.models import Experience

migration = importlib.import_module("portfolio.migrations.0009_seed_journey_entries")
JOURNEY_ENTRIES = migration.JOURNEY_ENTRIES
SEEDED_COUNT = len(JOURNEY_ENTRIES)


class JourneySeedTests(TestCase):
    def seed(self) -> None:
        migration.seed_journey_entries(global_apps, None)

    def test_fresh_database_receives_all_six_bilingual_entries(self):
        Experience.objects.all().delete()
        self.seed()
        entries = Experience.objects.order_by("order")
        self.assertEqual(SEEDED_COUNT, 6)
        self.assertEqual(entries.count(), SEEDED_COUNT)
        for entry in entries:
            with self.subTest(role=entry.role):
                self.assertTrue(entry.seed_key)
                self.assertTrue(entry.is_visible)
                self.assertTrue(entry.role)
                self.assertTrue(entry.role_fa)
                self.assertTrue(entry.description)
                self.assertTrue(entry.description_fa)
                self.assertIsNone(entry.start_date)
                self.assertIsNone(entry.end_date)

    def test_running_more_than_once_does_not_duplicate(self):
        Experience.objects.all().delete()
        self.seed()
        self.seed()
        self.assertEqual(Experience.objects.count(), SEEDED_COUNT)

    def test_existing_hand_entered_entry_is_adopted_unchanged(self):
        Experience.objects.all().delete()
        existing = Experience.objects.create(
            role="Learning Python & Django",
            role_fa="یادگیری پایتون و دجانگو",
            description="Copy the owner wrote.",
            description_fa="متن دلخواه فارسی.",
            order=99,
        )
        self.seed()
        existing.refresh_from_db()
        self.assertEqual(Experience.objects.count(), SEEDED_COUNT)
        self.assertEqual(existing.seed_key, "journey-python-django")
        # Customised content and ordering survive untouched.
        self.assertEqual(existing.description, "Copy the owner wrote.")
        self.assertEqual(existing.description_fa, "متن دلخواه فارسی.")
        self.assertEqual(existing.order, 99)

    def test_renaming_a_seeded_entry_does_not_create_a_copy(self):
        Experience.objects.all().delete()
        self.seed()
        entry = Experience.objects.get(seed_key="journey-python-django")
        entry.role = "Python and Django, restudied"
        entry.role_fa = "پایتون و دجانگو، بازخوانی"
        entry.save()
        self.seed()
        self.assertEqual(Experience.objects.count(), SEEDED_COUNT)

    def test_unrelated_entries_are_left_alone(self):
        unrelated = Experience.objects.create(role="Unrelated role", order=1)
        self.seed()
        unrelated.refresh_from_db()
        self.assertIsNone(unrelated.seed_key)
        self.assertEqual(Experience.objects.filter(role="Unrelated role").count(), 1)

    def test_unseeding_keeps_rows(self):
        Experience.objects.all().delete()
        self.seed()
        migration.unseed_journey_entries(global_apps, None)
        self.assertEqual(Experience.objects.count(), SEEDED_COUNT)
        self.assertFalse(Experience.objects.exclude(seed_key__isnull=True).exists())

    def test_about_page_lists_all_six_entries_in_both_languages(self):
        for url, field in (("/about/", "role"), ("/fa/about/", "role_fa")):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.context["experiences"]), SEEDED_COUNT)
                body = response.content.decode()
                for spec in JOURNEY_ENTRIES:
                    self.assertIn(spec[field].replace("&", "&amp;"), body)
