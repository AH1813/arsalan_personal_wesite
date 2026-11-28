"""Small helpers that keep the test-suite readable."""

from __future__ import annotations

import time

from django.core import signing
from django.test import SimpleTestCase, TestCase
from django.utils import translation

from portfolio.forms import CONTACT_TIMESTAMP_SALT
from portfolio.models import Article, Project, ProjectCategory, Technology


def make_project(**overrides) -> Project:
    data = {
        "title": "Sample Project",
        "summary": "A short summary.",
        "description": "First paragraph.\n\nSecond paragraph.",
        "is_published": True,
    }
    data.update(overrides)
    return Project.objects.create(**data)


def make_article(**overrides) -> Article:
    data = {
        "title": "Sample Article",
        "excerpt": "A short excerpt.",
        "body": "First paragraph.\n\nSecond paragraph.",
        "is_published": True,
    }
    data.update(overrides)
    return Article.objects.create(**data)


def contact_payload(**overrides) -> dict:
    """A valid contact submission, including a signed timestamp."""
    data = {
        "name": "A Visitor",
        "email": "visitor@example.com",
        "subject": "Hello",
        "message": "This is a valid message body.",
        "website": "",
        "timestamp": signing.dumps(time.time() - 30, salt=CONTACT_TIMESTAMP_SALT),
    }
    data.update(overrides)
    return data


class SiteTestCase(TestCase):
    """Starts every test in English.

    ``LocaleMiddleware`` activates a language for each request but does not
    deactivate it afterwards, so a test that renders a Persian page would
    otherwise leak that language into the following tests.
    """

    def setUp(self):
        super().setUp()
        translation.activate("en")

    def tearDown(self):
        translation.deactivate()
        super().tearDown()


class SiteSimpleTestCase(SimpleTestCase):
    def setUp(self):
        super().setUp()
        translation.activate("en")

    def tearDown(self):
        translation.deactivate()
        super().tearDown()


def make_taxonomy():
    category = ProjectCategory.objects.create(name="Web apps", name_fa="برنامه‌های وب")
    technology = Technology.objects.create(name="Django")
    return category, technology
