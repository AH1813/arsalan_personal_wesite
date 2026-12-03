"""Regression tests for the duplicate “Web applications” category merge."""

from __future__ import annotations

import importlib

from django.apps import apps as django_apps
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from portfolio.models import Project, ProjectCategory, Technology

from .factories import SiteTestCase, make_project

migration = importlib.import_module(
    "portfolio.migrations.0015_merge_duplicate_web_categories"
)


class _FakeSchemaEditor:
    """The migration only needs ``connection.alias``."""

    class _Connection:
        alias = "default"

    connection = _Connection()


def run_merge() -> None:
    migration.merge_categories(django_apps, _FakeSchemaEditor())


class CategoryMergeTests(TestCase):
    def setUp(self):
        self.canonical = ProjectCategory.objects.create(
            name="Web applications", name_fa="برنامه‌های وب", slug="web-applications", order=5
        )
        self.duplicate = ProjectCategory.objects.create(
            name="Web applications", name_fa="برنامه‌های وب", slug="web", order=1
        )

    def test_projects_move_to_the_canonical_category(self):
        technology = Technology.objects.create(name="Django")
        project = Project.objects.create(
            title="City Market",
            title_fa="بازار شهر",
            summary="A market place.",
            summary_fa="یک بازار.",
            description="Long description.",
            description_fa="توضیح بلند.",
            category=self.duplicate,
            live_url="https://example.com/live",
            source_url="https://example.com/source",
            featured=True,
            order=1,
            is_published=True,
            published_at=timezone.now(),
        )
        project.technologies.add(technology)

        run_merge()

        project.refresh_from_db()
        self.assertEqual(project.category_id, self.canonical.pk)
        # Nothing else about the project may change.
        self.assertEqual(project.title, "City Market")
        self.assertEqual(project.title_fa, "بازار شهر")
        self.assertEqual(project.summary_fa, "یک بازار.")
        self.assertEqual(project.description_fa, "توضیح بلند.")
        self.assertEqual(project.live_url, "https://example.com/live")
        self.assertEqual(project.source_url, "https://example.com/source")
        self.assertTrue(project.featured)
        self.assertTrue(project.is_published)
        self.assertEqual(project.order, 1)
        self.assertEqual(list(project.technologies.all()), [technology])
        self.assertFalse(ProjectCategory.objects.filter(pk=self.duplicate.pk).exists())
        self.assertTrue(ProjectCategory.objects.filter(slug="web-applications").exists())

    def test_merge_is_idempotent(self):
        make_project(title="City Market", category=self.duplicate)
        run_merge()
        run_merge()
        self.assertEqual(
            ProjectCategory.objects.filter(name__iexact="Web applications").count(), 1
        )
        self.assertEqual(Project.objects.get(title="City Market").category_id, self.canonical.pk)

    def test_other_categories_are_untouched(self):
        other = ProjectCategory.objects.create(name="Design", slug="design")
        project = make_project(title="Signal", category=other)
        run_merge()
        project.refresh_from_db()
        self.assertEqual(project.category_id, other.pk)
        self.assertTrue(ProjectCategory.objects.filter(pk=other.pk).exists())

    def test_no_categories_is_a_no_op(self):
        ProjectCategory.objects.all().delete()
        run_merge()  # must not raise on a fresh database
        self.assertFalse(ProjectCategory.objects.exists())

    def test_existing_record_is_promoted_when_no_canonical_exists(self):
        self.canonical.delete()
        project = make_project(title="City Market", category=self.duplicate)
        run_merge()
        project.refresh_from_db()
        promoted = ProjectCategory.objects.get(pk=self.duplicate.pk)
        self.assertEqual(promoted.slug, "web-applications")
        self.assertEqual(project.category_id, promoted.pk)

    def test_reverse_recreates_the_empty_duplicate(self):
        make_project(title="City Market", category=self.duplicate)
        run_merge()
        migration.restore_category(django_apps, _FakeSchemaEditor())
        restored = ProjectCategory.objects.get(slug="web")
        self.assertEqual(restored.name, "Web applications")
        self.assertEqual(restored.projects.count(), 0)
        self.assertEqual(Project.objects.get(title="City Market").category.slug, "web-applications")


class ProjectFilterTests(SiteTestCase):
    def test_one_web_applications_filter_pill_remains(self):
        canonical = ProjectCategory.objects.create(
            name="Web applications", slug="web-applications", order=5
        )
        duplicate = ProjectCategory.objects.create(
            name="Web applications", slug="web", order=1
        )
        make_project(title="Aurora", category=canonical)
        make_project(title="City Market", category=duplicate)

        run_merge()

        body = self.client.get(reverse("project_list")).content.decode()
        import re

        pills = re.findall(r'href="\?category=([^"]+)"', body)
        self.assertEqual(pills, ["web-applications"])

    def test_merged_project_is_listed_under_the_canonical_filter(self):
        canonical = ProjectCategory.objects.create(
            name="Web applications", slug="web-applications", order=5
        )
        duplicate = ProjectCategory.objects.create(
            name="Web applications", slug="web", order=1
        )
        make_project(title="City Market", category=duplicate)
        run_merge()

        response = self.client.get(
            reverse("project_list"), {"category": "web-applications"}
        )
        self.assertContains(response, "City Market")
        self.assertEqual(response.context["categories"].count(), 1)
        self.assertEqual(response.context["categories"][0].pk, canonical.pk)
