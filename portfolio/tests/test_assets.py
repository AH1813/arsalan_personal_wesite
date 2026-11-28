"""Static asset contracts: every social platform needs a real icon."""

from __future__ import annotations

from pathlib import Path

from django.conf import settings

from portfolio.models import SocialLink

from .factories import SiteSimpleTestCase

ICONS_PATH = Path(settings.BASE_DIR) / "templates" / "partials" / "icons.html"
SHARE_ICONS = ("x", "linkedin", "whatsapp", "mail", "globe")


class SocialIconTests(SiteSimpleTestCase):
    def setUp(self):
        super().setUp()
        self.sprite = ICONS_PATH.read_text(encoding="utf-8")

    def test_every_social_platform_has_an_icon(self):
        missing = [
            platform
            for platform, _label in SocialLink.ICON_CHOICES
            if f'id="icon-{platform}"' not in self.sprite
        ]
        self.assertEqual(missing, [], f"Missing SVG symbols: {missing}")

    def test_share_targets_have_icons(self):
        for name in SHARE_ICONS:
            with self.subTest(icon=name):
                self.assertIn(f'id="icon-{name}"', self.sprite)

    def test_social_choices_are_unique(self):
        platforms = [platform for platform, _label in SocialLink.ICON_CHOICES]
        self.assertEqual(len(platforms), len(set(platforms)))
