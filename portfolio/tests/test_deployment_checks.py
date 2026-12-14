"""Production-readiness checks that catch silent deployment mistakes.

Both checks are quiet in development: they only speak up when ``DEBUG`` is off
or when contact notifications are switched on.
"""

from __future__ import annotations

from django.test import SimpleTestCase, override_settings

from portfolio.checks import (
    allowed_hosts_is_production_ready,
    contact_sender_address_is_usable,
)


class AllowedHostsCheckTests(SimpleTestCase):
    def test_local_hosts_only_is_reported_in_production(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["127.0.0.1", "localhost"]):
            messages = allowed_hosts_is_production_ready(None)
        self.assertEqual([message.id for message in messages], ["portfolio.W002"])

    def test_public_hostname_is_accepted(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["127.0.0.1", "arsalan.example.com"]):
            self.assertEqual(allowed_hosts_is_production_ready(None), [])

    def test_wildcard_host_is_accepted(self):
        with override_settings(DEBUG=False, ALLOWED_HOSTS=["*"]):
            self.assertEqual(allowed_hosts_is_production_ready(None), [])

    def test_development_never_warns(self):
        with override_settings(DEBUG=True, ALLOWED_HOSTS=["127.0.0.1"]):
            self.assertEqual(allowed_hosts_is_production_ready(None), [])


class ContactSenderCheckTests(SimpleTestCase):
    def test_placeholder_sender_is_reported_when_notifications_are_on(self):
        with override_settings(
            CONTACT_NOTIFY_EMAIL="owner@example.net",
            DEFAULT_FROM_EMAIL="ARSALAN <no-reply@localhost>",
        ):
            messages = contact_sender_address_is_usable(None)
        self.assertEqual([message.id for message in messages], ["portfolio.W003"])

    def test_real_sender_is_accepted(self):
        with override_settings(
            CONTACT_NOTIFY_EMAIL="owner@example.net",
            DEFAULT_FROM_EMAIL="ARSALAN <no-reply@arsalan.com>",
        ):
            self.assertEqual(contact_sender_address_is_usable(None), [])

    def test_no_notification_means_nothing_to_report(self):
        with override_settings(
            CONTACT_NOTIFY_EMAIL="",
            DEFAULT_FROM_EMAIL="ARSALAN <no-reply@localhost>",
        ):
            self.assertEqual(contact_sender_address_is_usable(None), [])
