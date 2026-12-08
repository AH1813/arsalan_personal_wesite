"""The social-profile restore command, and the links it puts back on the page.

The four profiles were once saved through Django Admin into a local database.
Because ``db.sqlite3`` is git-ignored, that data never travelled with the
repository: a restored workspace (or a new deployment) starts with an empty
database and therefore no social links at all.  These tests pin the repeatable
fix — exact URLs, no duplicates — and that the result is visible to visitors.
"""

from __future__ import annotations

from io import StringIO

from django.core.management import call_command

from portfolio.management.commands.sync_social_links import DEFAULT_PROFILES
from portfolio.models import SiteSettings, SocialLink

from .factories import SiteTestCase

INSTAGRAM = dict(DEFAULT_PROFILES)["instagram"]
GITHUB = dict(DEFAULT_PROFILES)["github"]


class SyncSocialLinksCommandTests(SiteTestCase):
    def run_command(self, *args) -> str:
        output = StringIO()
        call_command("sync_social_links", *args, stdout=output, stderr=output)
        return output.getvalue()

    def test_creates_every_profile_with_its_exact_url(self):
        self.run_command()
        self.assertEqual(SocialLink.objects.count(), len(DEFAULT_PROFILES))
        for order, (platform, url) in enumerate(DEFAULT_PROFILES, start=1):
            with self.subTest(platform=platform):
                link = SocialLink.objects.get(platform=platform)
                self.assertEqual(link.url, url)
                self.assertEqual(link.order, order)
                self.assertTrue(link.is_visible)
                self.assertEqual(link.site_id, 1)

    def test_a_second_run_updates_in_place_instead_of_duplicating(self):
        self.run_command()
        before = dict(SocialLink.objects.values_list("platform", "pk"))
        output = self.run_command()
        self.assertEqual(SocialLink.objects.count(), len(DEFAULT_PROFILES))
        self.assertEqual(dict(SocialLink.objects.values_list("platform", "pk")), before)
        self.assertIn("unchanged", output)

    def test_placeholder_rows_are_repaired_not_duplicated(self):
        site = SiteSettings.load()
        site.save()
        stale = SocialLink.objects.create(
            site=site, platform="instagram", url="https://instagram.com/", order=9
        )
        other = SocialLink.objects.create(
            site=site, platform="website", url="https://example.com/", order=5
        )

        self.run_command()

        stale.refresh_from_db()
        self.assertEqual(stale.url, INSTAGRAM)
        self.assertEqual(stale.order, 1)
        self.assertEqual(SocialLink.objects.filter(platform="instagram").count(), 1)
        # Links for platforms this command does not manage are never touched.
        other.refresh_from_db()
        self.assertEqual(other.url, "https://example.com/")
        self.assertEqual(other.order, 5)

    def test_hidden_links_are_made_visible_again(self):
        site = SiteSettings.load()
        site.save()
        hidden = SocialLink.objects.create(
            site=site, platform="github", url=GITHUB, order=2, is_visible=False
        )
        self.run_command()
        hidden.refresh_from_db()
        self.assertTrue(hidden.is_visible)

    def test_linkedin_and_youtube_are_not_invented(self):
        self.run_command()
        self.assertFalse(
            SocialLink.objects.filter(platform__in=["linkedin", "youtube"]).exists()
        )

    def test_dry_run_reports_without_writing(self):
        output = self.run_command("--dry-run")
        self.assertEqual(SocialLink.objects.count(), 0)
        self.assertIn("create", output)
        self.assertIn("nothing was written", output)

    def test_duplicates_are_reported_and_only_pruned_on_request(self):
        site = SiteSettings.load()
        site.save()
        first = SocialLink.objects.create(
            site=site, platform="github", url="https://github.com/", order=1
        )
        SocialLink.objects.create(
            site=site, platform="github", url="https://github.com/duplicate", order=2
        )

        output = self.run_command()
        self.assertEqual(SocialLink.objects.filter(platform="github").count(), 2)
        self.assertIn("duplicate", output.lower())
        first.refresh_from_db()
        self.assertEqual(first.url, GITHUB)

        self.run_command("--prune")
        self.assertEqual(
            list(SocialLink.objects.filter(platform="github").values_list("pk", flat=True)),
            [first.pk],
        )

    def test_running_without_site_settings_still_creates_the_singleton(self):
        self.assertFalse(SiteSettings.objects.exists())
        self.run_command()
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SocialLink.objects.count(), len(DEFAULT_PROFILES))


class SocialLinksRenderTests(SiteTestCase):
    """Every restored profile must reach the hero and the footer."""

    def setUp(self):
        super().setUp()
        output = StringIO()
        call_command("sync_social_links", stdout=output, stderr=output)

    def test_hero_and_footer_show_all_four_profiles_in_both_languages(self):
        for page_url in ("/", "/fa/"):
            with self.subTest(page=page_url):
                html = self.client.get(page_url).content.decode()
                hero = html.split('class="hero-social', 1)[1].split("</ul>", 1)[0]
                footer = html.split('class="social-list"', 1)[1].split("</ul>", 1)[0]
                for _platform, url in DEFAULT_PROFILES:
                    self.assertEqual(hero.count(f'href="{url}"'), 1)
                    self.assertEqual(footer.count(f'href="{url}"'), 1)

    def test_no_unprovided_platform_is_rendered(self):
        html = self.client.get("/").content.decode()
        self.assertNotIn("#icon-linkedin", html)
        self.assertNotIn("#icon-youtube", html)
