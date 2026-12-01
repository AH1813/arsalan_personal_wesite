"""Homepage hero: real HTML copy over the supplied reference artwork."""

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

    def test_hero_renders_the_artwork_stage(self):
        """The hero art is the supplied reference plate, served as an image."""
        html = self.client.get("/").content.decode()
        for hook in ("hero-stage", "hero-artwork", "hero-artwork.webp"):
            with self.subTest(hook=hook):
                self.assertIn(hook, html)

    def test_artwork_is_decorative_and_the_copy_is_markup(self):
        """No word of the hero lives in the image; the copy is real HTML."""
        html = self.client.get("/").content.decode()
        self.assertIn('<img class="hero-artwork"', html)
        self.assertIn('alt=""', html)
        self.assertIn("aria-hidden=\"true\">\n        <picture>", html)
        self.assertIn('<h1 class="hero-name reveal" id="hero-name">ARSALAN</h1>', html)
        self.assertIn('<p class="hero-role reveal">Software Developer</p>', html)

    def test_hero_artwork_is_preloaded_in_webp(self):
        html = self.client.get("/").content.decode()
        self.assertIn(
            '<link rel="preload" as="image" type="image/webp" href="/static/img/hero-artwork.webp" fetchpriority="high">',
            html,
        )

    def test_persian_hero_is_rtl_and_translated(self):
        response = self.client.get("/fa/")
        html = response.content.decode()
        self.assertIn('dir="rtl"', html)
        self.assertIn("توسعه‌دهنده نرم‌افزار", html)
        self.assertIn("ایده‌ها را به واقعیت تبدیل می‌کنم", html)
        self.assertNotIn("Turning Ideas Into Reality", html)
