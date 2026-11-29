"""Reference hero: hierarchy, portrait slot and Persian RTL rendering."""

from __future__ import annotations

from django.test import TestCase

from ..models import SiteSettings


class HeroTests(TestCase):
    def setUp(self):
        site = SiteSettings.load()
        site.brand_name = "ARSALAN"
        site.job_title = "Software Developer"
        site.job_title_fa = "توسعه‌دهنده نرم‌افزار"
        site.hero_title = "Turning Ideas Into Reality"
        site.hero_title_fa = "ایده‌ها را به واقعیت تبدیل می‌کنم"
        site.hero_title_accent = ""
        site.hero_title_accent_fa = ""
        site.save()

    def test_hero_shows_role_name_and_tagline(self):
        html = self.client.get("/").content.decode()
        for text in ("Software Developer", "ARSALAN", "Turning Ideas Into Reality"):
            with self.subTest(text=text):
                self.assertIn(text, html)

    def test_hero_renders_geometric_stage(self):
        html = self.client.get("/").content.decode()
        for hook in ("hero-stage", "hero-geometry", "geo-shape", "hero-portrait"):
            with self.subTest(hook=hook):
                self.assertIn(hook, html)

    def test_hero_uses_the_transparent_cut_out(self):
        """The hero serves a cut-out with a real alpha matte, not a CSS filter."""
        html = self.client.get("/").content.decode()
        self.assertIn("profile-cutout", html)
        self.assertIn('type="image/webp"', html)

    def test_hero_has_exactly_one_portrait_source(self):
        """The real photo when it exists, otherwise the geometric emblem."""
        html = self.client.get("/").content.decode()
        sources = html.count('class="portrait-img"') + html.count('class="portrait-emblem"')
        self.assertEqual(sources, 1)

    def test_persian_hero_is_rtl_and_translated(self):
        response = self.client.get("/fa/")
        html = response.content.decode()
        self.assertIn('dir="rtl"', html)
        self.assertIn("توسعه‌دهنده نرم‌افزار", html)
        self.assertIn("ایده‌ها را به واقعیت تبدیل می‌کنم", html)
        self.assertNotIn("Turning Ideas Into Reality", html)
