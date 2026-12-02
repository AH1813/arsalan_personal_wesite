"""Guards for one Persian spelling of the framework name across the site."""

from __future__ import annotations

import importlib

from django.apps import apps as global_apps
from django.test import TestCase

from portfolio.models import Experience

seed = importlib.import_module("portfolio.migrations.0009_seed_journey_entries")
spelling = importlib.import_module("portfolio.migrations.0013_fix_django_spelling")

MISSPELLINGS = ("دجانگو", "دیجانتو")


class JourneySpellingTests(TestCase):
    def test_seed_entries_use_the_site_spelling(self):
        for spec in seed.JOURNEY_ENTRIES:
            for field in ("role_fa", "description_fa"):
                with self.subTest(seed_key=spec["seed_key"], field=field):
                    for wrong in MISSPELLINGS:
                        self.assertNotIn(wrong, spec[field])
        python_entry = next(
            spec
            for spec in seed.JOURNEY_ENTRIES
            if spec["seed_key"] == "journey-python-django"
        )
        self.assertIn("جنگو", python_entry["role_fa"])
        self.assertIn("جنگو", python_entry["description_fa"])

    def test_untouched_seeded_rows_are_corrected(self):
        Experience.objects.all().delete()
        for spec in seed.JOURNEY_ENTRIES:
            Experience.objects.create(**spec)
        for seed_key, field, old, _new in spelling.SPELLING:
            Experience.objects.filter(seed_key=seed_key).update(**{field: old})

        spelling.forwards(global_apps, None)

        for seed_key, field, _old, new in spelling.SPELLING:
            with self.subTest(seed_key=seed_key, field=field):
                self.assertEqual(
                    getattr(Experience.objects.get(seed_key=seed_key), field), new
                )

    def test_customised_copy_is_never_rewritten(self):
        Experience.objects.all().delete()
        custom = "متن دلخواه من با دیجانتو."
        Experience.objects.create(
            seed_key="journey-city-market",
            kind="project",
            order=40,
            role="City Market",
            role_fa="سایت مارکت",
            description="Owner copy.",
            description_fa=custom,
        )

        spelling.forwards(global_apps, None)

        entry = Experience.objects.get(seed_key="journey-city-market")
        self.assertEqual(entry.description_fa, custom)
        self.assertEqual(entry.description, "Owner copy.")

    def test_correction_leaves_english_copy_and_facts_alone(self):
        Experience.objects.all().delete()
        for spec in seed.JOURNEY_ENTRIES:
            Experience.objects.create(**spec)
        before = {
            entry.seed_key: (entry.role, entry.description, entry.order, entry.kind)
            for entry in Experience.objects.all()
        }

        spelling.forwards(global_apps, None)

        for entry in Experience.objects.all():
            with self.subTest(seed_key=entry.seed_key):
                self.assertEqual(
                    (entry.role, entry.description, entry.order, entry.kind),
                    before[entry.seed_key],
                )
                self.assertIsNone(entry.start_date)
                self.assertIsNone(entry.end_date)

    def test_reversing_restores_the_previous_spelling(self):
        Experience.objects.all().delete()
        for spec in seed.JOURNEY_ENTRIES:
            Experience.objects.create(**spec)
        for seed_key, field, old, _new in spelling.SPELLING:
            Experience.objects.filter(seed_key=seed_key).update(**{field: old})

        spelling.forwards(global_apps, None)
        spelling.backwards(global_apps, None)

        for seed_key, field, old, _new in spelling.SPELLING:
            with self.subTest(seed_key=seed_key, field=field):
                self.assertEqual(
                    getattr(Experience.objects.get(seed_key=seed_key), field), old
                )
