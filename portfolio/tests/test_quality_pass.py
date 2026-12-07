"""Regressions for the accessibility, SEO and markup fixes.

These describe what a visitor or a screen reader actually receives, not the
internal implementation: an announced form error, a portrait that is not hidden
from assistive technology, and a social preview image on every page.
"""

from __future__ import annotations

import re

from django.test import TestCase, override_settings
from django.urls import reverse

from ..models import SiteSettings
from .factories import contact_payload


class ContactFormAccessibilityTests(TestCase):
    def setUp(self):
        SiteSettings.load()

    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_invalid_submission_marks_the_field_and_links_its_error(self):
        response = self.client.post(
            reverse("contact"), contact_payload(name="", message="")
        )
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()

        self.assertIn('aria-invalid="true"', html)
        self.assertIn('aria-describedby="id_name_error"', html)
        self.assertIn('aria-describedby="id_message_error"', html)
        # The message the attribute points at really exists.
        self.assertIn('id="id_name_error"', html)
        self.assertIn('id="id_message_error"', html)

    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_only_the_first_invalid_field_is_focused(self):
        html = self.client.post(
            reverse("contact"), contact_payload(name="", message="")
        ).content.decode()
        focused = re.findall(r'<input[^>]*\bautofocus="autofocus"[^>]*>', html)
        self.assertEqual(len(focused), 1)
        # The focused control is the first invalid field, not the valid email.
        self.assertIn('name="name"', focused[0])

    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_valid_field_is_not_marked_invalid(self):
        html = self.client.post(
            reverse("contact"), contact_payload(name="", message="")
        ).content.decode()
        self.assertNotIn('name="email" aria-invalid="true"', html)

    def test_untouched_form_has_no_error_attributes(self):
        html = self.client.get(reverse("contact")).content.decode()
        self.assertNotIn("aria-invalid", html)
        self.assertNotIn("aria-describedby", html)


class AboutPortraitAccessibilityTests(TestCase):
    def test_portrait_is_announced_instead_of_hidden(self):
        """The portrait carries the owner's identity, so it must not sit inside
        an aria-hidden container that also gives it an alt text."""
        html = self.client.get(reverse("about")).content.decode()
        self.assertIn('class="about-portrait reveal"', html)
        self.assertNotIn('class="about-portrait reveal" aria-hidden', html)


class SocialPreviewTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.load()

    def test_home_falls_back_to_the_hero_artwork_when_no_og_image_is_set(self):
        self.site.og_image = ""
        self.site.save()
        html = self.client.get("/").content.decode()
        self.assertIn('property="og:image"', html)
        self.assertIn("img/hero-scene.jpg", html)
        self.assertIn('name="twitter:image"', html)
        self.assertIn('content="summary_large_image"', html)

    def test_pages_without_their_own_image_use_the_same_fallback(self):
        self.site.og_image = ""
        self.site.save()
        for url in ("/about/", "/projects/", "/resume/", "/contact/", "/fa/"):
            html = self.client.get(url).content.decode()
            self.assertIn("img/hero-scene.jpg", html, url)
