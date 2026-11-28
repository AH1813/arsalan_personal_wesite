"""Security and configuration defaults.

These tests document the safe defaults: HSTS and forwarded-protocol trust are
opt-in, and the suite itself is detected without relying on argv positions.
"""

from __future__ import annotations

from django.conf import settings

from .factories import SiteSimpleTestCase


class SecurityDefaultsTests(SiteSimpleTestCase):
    def test_test_mode_is_detected(self):
        self.assertTrue(settings.TESTING)

    def test_hsts_is_opt_in(self):
        self.assertEqual(getattr(settings, "SECURE_HSTS_SECONDS", 0), 0)
        self.assertFalse(getattr(settings, "SECURE_HSTS_INCLUDE_SUBDOMAINS", False))
        self.assertFalse(getattr(settings, "SECURE_HSTS_PRELOAD", False))

    def test_forwarded_proto_is_not_trusted_by_default(self):
        self.assertFalse(settings.USE_X_FORWARDED_PROTO)
        self.assertIsNone(getattr(settings, "SECURE_PROXY_SSL_HEADER", None))

    def test_https_redirect_is_disabled_while_testing(self):
        self.assertFalse(settings.SECURE_SSL_REDIRECT)

    def test_always_on_security_headers(self):
        self.assertTrue(settings.SECURE_CONTENT_TYPE_NOSNIFF)
        self.assertEqual(settings.X_FRAME_OPTIONS, "DENY")
        self.assertEqual(settings.SECURE_REFERRER_POLICY, "strict-origin-when-cross-origin")
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)

    def test_languages_are_configured(self):
        self.assertEqual([code for code, _label in settings.LANGUAGES], ["en", "fa"])
