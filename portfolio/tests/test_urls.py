from django.test import RequestFactory
from django.urls import reverse
from django.utils import translation

from portfolio.langtools import language_alternates, switch_language_path
from portfolio.tests.factories import SiteSimpleTestCase


class UrlTests(SiteSimpleTestCase):
    def test_english_urls_have_no_prefix(self):
        self.assertEqual(reverse("home"), "/")
        self.assertEqual(reverse("project_list"), "/projects/")
        self.assertEqual(reverse("blog_list"), "/journal/")
        self.assertEqual(reverse("contact"), "/contact/")

    def test_persian_urls_are_prefixed(self):
        with translation.override("fa"):
            self.assertEqual(reverse("home"), "/fa/")
            self.assertEqual(reverse("project_list"), "/fa/projects/")
            self.assertEqual(reverse("article_detail", args=["hello"]), "/fa/journal/hello/")

    def test_every_public_route_resolves(self):
        for name in [
            "home",
            "about",
            "project_list",
            "blog_list",
            "contact",
            "robots_txt",
            "sitemap",
        ]:
            self.assertTrue(reverse(name).startswith("/"))


class LanguageSwitchTests(SiteSimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def _request(self, path, query=""):
        request = self.factory.get(path + (f"?{query}" if query else ""))
        if query:
            request.META["QUERY_STRING"] = query
        return request

    def test_english_to_persian(self):
        request = self._request("/projects/")
        self.assertEqual(switch_language_path(request, "fa"), "/fa/projects/")

    def test_root_keeps_trailing_slash(self):
        request = self._request("/")
        self.assertEqual(switch_language_path(request, "fa"), "/fa/")

    def test_persian_to_english(self):
        with translation.override("fa"):
            request = self._request("/fa/projects/")
            self.assertEqual(switch_language_path(request, "en"), "/projects/")

    def test_query_string_is_preserved(self):
        request = self._request("/journal/", "q=django")
        self.assertEqual(switch_language_path(request, "fa"), "/fa/journal/?q=django")

    def test_alternates_include_both_languages(self):
        request = self._request("/about/")
        alternates = language_alternates(request)
        self.assertEqual([item["code"] for item in alternates], ["en", "fa"])
        self.assertTrue(alternates[0]["is_current"])
        self.assertEqual(alternates[1]["url"], "/fa/about/")
