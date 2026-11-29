"""Tests for the demo-content management command."""

from __future__ import annotations

from io import StringIO

from django.core.management import call_command
from django.utils import timezone

from portfolio.management.commands.seed_demo import ARTICLES, PROJECTS, SKILLS
from portfolio.models import Article, Project, SiteSettings, Skill

from .factories import SiteTestCase


class SeedDemoTests(SiteTestCase):
    def _run(self) -> str:
        output = StringIO()
        call_command("seed_demo", stdout=output)
        return output.getvalue()

    def test_command_creates_the_expected_content(self):
        self._run()
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertEqual(Article.objects.count(), len(ARTICLES))
        self.assertEqual(Skill.objects.count(), len(SKILLS))
        self.assertEqual(SiteSettings.objects.count(), 1)

    def test_created_content_is_published_and_dated(self):
        self._run()
        now = timezone.now()
        for project in Project.objects.all():
            with self.subTest(project=project.title):
                self.assertTrue(project.is_published)
                self.assertLessEqual(project.published_at, now)
                self.assertTrue(project.slug)
        self.assertTrue(Article.objects.filter(is_published=True).exists())

    def test_content_is_bilingual(self):
        self._run()
        self.assertTrue(Project.objects.exclude(title_fa="").exists())
        self.assertTrue(Article.objects.exclude(title_fa="").exists())
        self.assertTrue(Skill.objects.exclude(name_fa="").exists())
        # Long-form copy and site-wide identity must be bilingual too, or the
        # Persian pages would show English paragraphs.
        self.assertFalse(Project.objects.filter(description_fa="").exists())
        self.assertFalse(Article.objects.filter(body_fa="").exists())
        site = SiteSettings.load()
        for field in (
            "full_name_fa",
            "job_title_fa",
            "hero_lead_fa",
            "about_short_fa",
            "biography_fa",
            "footer_note_fa",
            "meta_description_fa",
        ):
            with self.subTest(field=field):
                self.assertTrue(getattr(site, field))

    def test_running_twice_does_not_duplicate_content(self):
        self._run()
        output = self._run()
        self.assertEqual(Project.objects.count(), len(PROJECTS))
        self.assertIn("already exists", output)
