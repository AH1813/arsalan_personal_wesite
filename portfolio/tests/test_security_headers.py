"""Security response headers: CSP, Permissions-Policy and their escape hatches."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

from .factories import SiteTestCase


class ContentSecurityPolicyTests(SiteTestCase):
    def test_public_pages_send_an_enforced_policy(self):
        policy = self.client.get(reverse("home")).headers[
            "Content-Security-Policy"
        ]
        self.assertIn("default-src 'self'", policy)
        self.assertIn("script-src 'self'", policy)
        self.assertIn("object-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertIn("base-uri 'self'", policy)
        self.assertIn("form-action 'self'", policy)
        self.assertIn("https://fonts.googleapis.com", policy)
        self.assertIn("https://fonts.gstatic.com", policy)

    def test_policy_is_strict(self):
        policy = self.client.get(reverse("home")).headers["Content-Security-Policy"]
        self.assertNotIn("unsafe-eval", policy)
        self.assertNotIn("*", policy)
        # Neither scripts nor styles fall back to inline code or markup.
        self.assertNotIn("'unsafe-inline'", policy)
        self.assertIn("style-src 'self' https://fonts.googleapis.com", policy)

    def test_policy_is_sent_in_both_languages(self):
        for path in ("/", "/fa/"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(
                    "Content-Security-Policy", response.headers
                )

    def test_report_only_mode_keeps_the_site_working(self):
        with override_settings(CSP_REPORT_ONLY=True):
            response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("Content-Security-Policy-Report-Only", response.headers)
        self.assertNotIn("Content-Security-Policy", response.headers)

    def test_policy_can_be_disabled(self):
        with override_settings(CSP_ENABLED=False):
            response = self.client.get(reverse("home"))
        self.assertNotIn("Content-Security-Policy", response.headers)
        # Permissions-Policy is independent and stays on.
        self.assertIn("Permissions-Policy", response.headers)

    def test_admin_is_excluded_from_the_policy(self):
        get_user_model().objects.create_superuser(
            username="owner", email="owner@example.com", password="a-long-password"
        )
        self.client.login(username="owner", password="a-long-password")
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Content-Security-Policy", response.headers)

    def test_permissions_policy_header(self):
        policy = self.client.get(reverse("home")).headers["Permissions-Policy"]
        self.assertIn("camera=()", policy)
        self.assertIn("microphone=()", policy)
        self.assertIn("geolocation=()", policy)

    def test_no_inline_script_is_used_on_the_public_site(self):
        """Only the JSON-LD data block may be inline; a strict CSP needs that."""
        body = self.client.get(reverse("home")).content.decode()
        self.assertIn('<script src="/static/js/theme-init.js"></script>', body)
        for line in body.splitlines():
            stripped = line.strip()
            if stripped.startswith("<script") and "ld+json" not in stripped:
                self.assertTrue(
                    stripped.startswith("<script src="),
                    f"inline script found: {stripped[:80]}",
                )
