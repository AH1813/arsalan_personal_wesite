"""Tests for the template filters and tags used across the site."""

from __future__ import annotations

from datetime import datetime, timezone as dt_timezone

from django.template import Context, Template
from django.test import RequestFactory
from django.utils import translation

from portfolio.templatetags.portfolio_tags import ldate, localize_number

from .factories import SiteSimpleTestCase


class LocalizeNumberTests(SiteSimpleTestCase):
    def test_english_keeps_latin_digits(self):
        self.assertEqual(localize_number(1204), "1204")

    def test_persian_uses_persian_digits(self):
        self.assertEqual(localize_number(1204, "fa"), "۱۲۰۴")

    def test_persian_follows_the_active_language(self):
        with translation.override("fa"):
            self.assertEqual(localize_number("2026"), "۲۰۲۶")

    def test_non_digits_are_preserved(self):
        self.assertEqual(localize_number("12 / 34", "fa"), "۱۲ / ۳۴")


class LdateTests(SiteSimpleTestCase):
    value = datetime(2026, 11, 16, 12, 0, tzinfo=dt_timezone.utc)

    def test_english_format(self):
        self.assertEqual(ldate(self.value), "Nov 16, 2026")

    def test_english_custom_format(self):
        self.assertEqual(ldate(self.value, "M Y"), "Nov 2026")

    def test_persian_uses_numeric_localized_dates(self):
        with translation.override("fa"):
            self.assertEqual(ldate(self.value), "۲۰۲۶/۱۱/۱۶")

    def test_empty_value_renders_nothing(self):
        self.assertEqual(ldate(None), "")


class QueryStringTests(SiteSimpleTestCase):
    def _render(self, tag: str, query: str = "") -> str:
        request = RequestFactory().get("/journal/" + query)
        template = Template("{% load portfolio_tags %}" + tag)
        return template.render(Context({"request": request}))

    def test_keeps_existing_parameters(self):
        output = self._render("{% query_string page=2 %}", "?q=django&page=1")
        self.assertIn("q=django", output)
        self.assertIn("page=2", output)
        self.assertNotIn("page=1", output)

    def test_removes_parameter_when_none(self):
        output = self._render("{% query_string page=None %}", "?q=django&page=2")
        self.assertNotIn("page=", output)
        self.assertIn("q=django", output)

    def test_empty_query_falls_back_to_current_path(self):
        # ``href=""`` would resolve to the filtered URL and keep the filter.
        self.assertEqual(self._render("{% query_string %}"), "/journal/")

    def test_empty_query_after_clearing_filters_points_at_path(self):
        output = self._render("{% query_string category=None page=None %}", "?category=design")
        self.assertEqual(output, "/journal/")
