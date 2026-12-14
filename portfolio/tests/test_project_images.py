"""Cover artwork for the five seeded projects.

The cards and the detail hero must show a real image in both languages, keep a
fixed size so the layout never jumps, and say honestly what the picture is.
"""

from __future__ import annotations

from PIL import Image
from django.contrib.staticfiles import finders

from portfolio.models import Project
from portfolio.project_art import COVER_SIZE, PROJECT_ART

from .factories import SiteTestCase, make_project


class ShippedArtworkTests(SiteTestCase):
    def test_every_entry_has_a_file_in_the_static_folder(self):
        for slug, art in PROJECT_ART.items():
            with self.subTest(slug=slug):
                self.assertTrue(
                    finders.find(art["file"]), f"{art['file']} is missing"
                )

    def test_every_file_is_a_webp_of_the_same_size(self):
        for slug, art in PROJECT_ART.items():
            with self.subTest(slug=slug):
                with Image.open(finders.find(art["file"])) as image:
                    self.assertEqual(image.format, "WEBP")
                    self.assertEqual(image.size, COVER_SIZE)

    def test_every_entry_has_alt_text_in_both_languages(self):
        for slug, art in PROJECT_ART.items():
            with self.subTest(slug=slug):
                self.assertTrue(art["alt"].strip())
                self.assertTrue(art["alt_fa"].strip())
                self.assertNotEqual(art["alt"], art["alt_fa"])

    def test_illustrations_say_that_they_are_illustrations(self):
        # Only the ARSALAN cover is a real screenshot; the rest must be honest.
        for slug, art in PROJECT_ART.items():
            if slug == "arsalan-personal-portfolio-website":
                self.assertIn("Screenshot", art["alt"])
                continue
            with self.subTest(slug=slug):
                self.assertIn("Illustration", art["alt"])


class ProjectCoverTests(SiteTestCase):
    def test_seeded_slug_gets_the_shipped_cover(self):
        project = make_project(title="City Market — Online Grocery Store")
        self.assertEqual(project.slug, "city-market-online-grocery-store")
        cover = project.cover
        self.assertIsNotNone(cover)
        self.assertIn("img/projects/city-market.webp", cover["url"])
        self.assertEqual((cover["width"], cover["height"]), COVER_SIZE)

    def test_unknown_project_still_has_no_cover(self):
        self.assertIsNone(make_project(title="Alpha Project", cover_image="").cover)

    def test_uploaded_image_wins_over_the_shipped_cover(self):
        project = make_project(title="City Market — Online Grocery Store")
        Project.objects.filter(pk=project.pk).update(cover_image="projects/custom.jpg")
        project.refresh_from_db()
        self.assertEqual(project.cover["url"], "/media/projects/custom.jpg")

    def test_cards_show_the_cover_with_localized_alt_text(self):
        make_project(title="City Market — Online Grocery Store")

        english = self.client.get("/projects/").content.decode()
        self.assertIn('src="/static/img/projects/city-market.webp"', english)
        self.assertIn('alt="Illustration for City Market', english)
        self.assertIn('width="1600"', english)

        persian = self.client.get("/fa/projects/").content.decode()
        self.assertIn('src="/static/img/projects/city-market.webp"', persian)
        self.assertIn("تصویرسازی برای سایت مارکت", persian)

    def test_detail_page_reuses_the_cover_for_social_previews(self):
        project = make_project(title="Arduino Sensor Experiments")
        response = self.client.get(project.get_absolute_url())
        body = response.content.decode()

        self.assertIn('class="detail-cover"', body)
        self.assertIn("img/projects/arduino-sensors.webp", body)
        self.assertIn('property="og:image"', body)
        self.assertIn('"image":', body)
        self.assertIn("Illustration of an Arduino experiment", body)
