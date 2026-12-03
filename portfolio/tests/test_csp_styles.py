"""``style-src`` needs no 'unsafe-inline': public pages carry no inline CSS.

The proficiency bars used to be sized with ``style="width: …%"``.  They are now
real ``<progress>`` elements filled from ``max``/``value`` and styled from
``static/css/site.css``, so the policy can drop 'unsafe-inline' for styles while
keeping ``script-src 'self'`` unchanged.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from django.urls import reverse

from portfolio.models import Skill

from .factories import SiteTestCase, make_article, make_project

# Every public page, in both languages.  Detail pages are added by the tests
# below because they need a published object.
PUBLIC_PATHS = (
    "/",
    "/fa/",
    "/about/",
    "/fa/about/",
    "/projects/",
    "/fa/projects/",
    "/journal/",
    "/fa/journal/",
    "/contact/",
    "/fa/contact/",
)


class InlineStyleAudit(HTMLParser):
    """Records inline ``style`` attributes and ``<style>`` elements."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.style_attributes: list[tuple[str, str]] = []
        self.style_elements = 0

    def handle_starttag(self, tag, attrs):
        if tag == "style":
            self.style_elements += 1
        for name, value in attrs:
            if name == "style":
                self.style_attributes.append((tag, value or ""))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def audit_inline_styles(html: str) -> InlineStyleAudit:
    parser = InlineStyleAudit()
    parser.feed(html)
    parser.close()
    return parser


class StyleSrcDirectiveTests(SiteTestCase):
    def _policy(self, path: str = "/") -> str:
        return self.client.get(path).headers["Content-Security-Policy"]

    def _directive(self, policy: str, name: str) -> str:
        directives = [part.strip() for part in policy.split(";") if part.strip()]
        return next(item for item in directives if item.startswith(f"{name} "))

    def test_style_src_allows_self_and_google_fonts_only(self):
        directive = self._directive(self._policy(), "style-src")
        self.assertEqual(directive, "style-src 'self' https://fonts.googleapis.com")

    def test_no_directive_needs_unsafe_inline(self):
        for path in ("/", "/fa/"):
            with self.subTest(path=path):
                self.assertNotIn("'unsafe-inline'", self._policy(path))

    def test_script_src_stays_strict(self):
        directive = self._directive(self._policy(), "script-src")
        self.assertEqual(directive, "script-src 'self'")

    def test_policy_is_unchanged_for_persian(self):
        policy = self._policy("/fa/")
        self.assertIn("style-src 'self' https://fonts.googleapis.com", policy)
        self.assertIn("default-src 'self'", policy)
        self.assertIn("frame-ancestors 'none'", policy)


class NoInlineStylesTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        project = make_project(title="Progress project")
        article = make_article(title="Progress article")
        self.paths = PUBLIC_PATHS + (
            reverse("project_detail", args=[project.slug]),
            reverse("article_detail", args=[article.slug]),
            f"/fa{reverse('project_detail', args=[project.slug])}",
            f"/fa{reverse('article_detail', args=[article.slug])}",
        )

    def test_public_pages_have_no_style_attributes_or_style_elements(self):
        for path in self.paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                audit = audit_inline_styles(response.content.decode())
                self.assertEqual(audit.style_attributes, [])
                self.assertEqual(audit.style_elements, 0)

    def test_pages_still_load_the_local_stylesheet(self):
        for path in ("/", "/fa/", "/about/", "/fa/about/"):
            with self.subTest(path=path):
                body = self.client.get(path).content.decode()
                self.assertIn('href="/static/css/site.css', body)
                self.assertIn('href="https://fonts.googleapis.com', body)


class SkillProgressTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        Skill.objects.create(
            name="Python", category="backend", proficiency=90, is_featured=True, order=1
        )
        Skill.objects.create(
            name="PostgreSQL", category="database", proficiency=5, is_featured=True, order=2
        )
        Skill.objects.create(
            name="Rust", category="backend", proficiency=0, is_featured=True, order=3
        )

    def _progress_tags(self, body: str, css_class: str) -> list[str]:
        return re.findall(
            rf'<progress class="{css_class}"[^>]*>', body
        )

    def test_home_renders_progress_with_max_and_value(self):
        body = self.client.get(reverse("home")).content.decode()
        tags = self._progress_tags(body, "skill-meter")
        # The skill with proficiency 0 keeps its name but gets no bar.
        self.assertEqual(len(tags), 2)
        self.assertIn('max="100"', tags[0])
        self.assertIn('value="90"', tags[0])
        self.assertIn('value="5"', tags[1])
        self.assertNotIn('value="0"', body)

    def test_about_renders_progress_and_matching_percentages(self):
        body = self.client.get(reverse("about")).content.decode()
        tags = self._progress_tags(body, "skill-bar")
        self.assertEqual(len(tags), 2)
        self.assertIn('value="90"', tags[0])
        self.assertIn('value="5"', tags[1])
        self.assertIn('<span class="skill-value">90%</span>', body)
        self.assertIn('<span class="skill-value">5%</span>', body)

    def test_persian_pages_keep_raw_values_and_localized_percentages(self):
        body = self.client.get("/fa/about/").content.decode()
        tags = self._progress_tags(body, "skill-bar")
        self.assertEqual(len(tags), 2)
        # ``value`` must stay ASCII so <progress> can parse it; only the visible
        # percentage is translated.
        self.assertIn('value="90"', tags[0])
        self.assertIn("۹۰%", body)

        home = self.client.get("/fa/").content.decode()
        home_tags = self._progress_tags(home, "skill-meter")
        self.assertEqual(len(home_tags), 2)
        self.assertIn('value="90"', home_tags[0])
