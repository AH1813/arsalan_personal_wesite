"""Contact notification email: sent when configured, never fatal otherwise."""

from __future__ import annotations

from django.core import mail
from django.core.mail.backends.base import BaseEmailBackend
from django.test import override_settings
from django.urls import reverse

from portfolio.models import ContactMessage

from .factories import SiteTestCase, contact_payload


class BrokenEmailBackend(BaseEmailBackend):
    """A mailbox that is down: sending must not break the visitor's request."""

    def send_messages(self, email_messages):
        raise RuntimeError("mail server unavailable")


class ContactNotificationTests(SiteTestCase):
    def test_message_is_emailed_to_the_configured_inbox(self):
        with override_settings(
            CONTACT_NOTIFY_EMAIL="owner@example.com",
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        ):
            response = self.client.post(reverse("contact"), contact_payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["owner@example.com"])
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_missing_configuration_still_stores_the_message(self):
        self.assertEqual(ContactMessage.objects.count(), 0)
        response = self.client.post(reverse("contact"), contact_payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_broken_mail_server_does_not_break_the_request(self):
        with override_settings(
            CONTACT_NOTIFY_EMAIL="owner@example.com",
            EMAIL_BACKEND="portfolio.tests.test_contact_notification.BrokenEmailBackend",
        ):
            with self.assertLogs("portfolio.views", level="WARNING") as logs:
                response = self.client.post(reverse("contact"), contact_payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertTrue(any("could not be sent" in line for line in logs.output))
