import re
from datetime import datetime, timezone as dt_timezone

from django.urls import reverse

from portfolio.i18n import CATALOG, SUPPORTED_LANGUAGES, translate
from portfolio.models import Experience, SiteSettings, Skill, Tag

from .factories import SiteTestCase, make_article, make_project

# Every English interface string whose Persian translation differs.  The list
# is derived from the catalogue so a new untranslated string is picked up
# automatically; add project names or example addresses to
# INTENTIONAL_ENGLISH only when they are meant to stay in English.
ENGLISH_UI_LABELS = sorted(
    {
        value
        for key, value in CATALOG["en"].items()
        if value != CATALOG["fa"][key]
        and value.isascii()
        and len(value) >= 4
        and "{" not in value
    }
)

INTENTIONAL_ENGLISH: set[str] = set()


def visible_text(html: str) -> str:
    """Text a visitor can read: markup, scripts and attributes removed."""
    html = re.sub(r"<script\b.*?</script>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<style\b.*?</style>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html).strip()


def whole_word_patterns(labels: list[str]):
    """Match labels as whole words so `required`/`datePublished` do not trip it."""
    return [
        (label, re.compile(rf"(?<![\w-]){re.escape(label)}(?![\w-])"))
        for label in labels
    ]


class CatalogueTests(SiteTestCase):
    def test_every_english_key_has_a_persian_translation(self):
        missing = [key for key in CATALOG["en"] if key not in CATALOG["fa"]]
        self.assertEqual(missing, [], f"Missing Persian translations: {missing}")

    def test_catalogues_have_matching_keys(self):
        self.assertEqual(set(CATALOG["en"]), set(CATALOG["fa"]))

    def test_translate_falls_back_to_english(self):
        self.assertEqual(translate("nav.home", "fa"), "خانه")
        self.assertEqual(translate("unknown.key"), "Key")

    def test_supported_languages_match_settings(self):
        self.assertIn("en", SUPPORTED_LANGUAGES)
        self.assertIn("fa", SUPPORTED_LANGUAGES)


class RenderedLanguageTests(SiteTestCase):
    def test_english_page_is_ltr(self):
        response = self.client.get("/")
        self.assertContains(response, 'dir="ltr"')
        self.assertContains(response, 'lang="en"')
        self.assertContains(response, "Home")

    def test_persian_page_is_rtl_with_translated_navigation(self):
        response = self.client.get("/fa/")
        self.assertContains(response, 'dir="rtl"')
        self.assertContains(response, 'lang="fa"')
        self.assertContains(response, "خانه")
        self.assertContains(response, "پروژه‌ها")

    def test_language_switcher_points_to_counterpart(self):
        response = self.client.get("/about/")
        self.assertContains(response, 'hreflang="fa"')
        self.assertContains(response, "/fa/about/")

    def test_persian_content_is_used_when_available(self):
        article = make_article(
            title="English title",
            title_fa="عنوان فارسی",
            excerpt="English excerpt",
            excerpt_fa="خلاصه فارسی",
        )
        response = self.client.get(f"/fa/journal/{article.slug}/")
        self.assertContains(response, "عنوان فارسی")
        self.assertNotContains(response, "English title")

    def test_persian_home_route_matches_english_content(self):
        article = make_article(title="Only English Title")
        response = self.client.get("/fa/journal/")
        self.assertContains(response, "Only English Title")

    def test_every_page_has_canonical_and_hreflang(self):
        for path in ["/", "/about/", "/projects/", "/journal/", "/contact/"]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'rel="canonical"')
                self.assertContains(response, 'hreflang="fa"')
                self.assertContains(response, 'hreflang="en"')

    def test_reverse_uses_active_language(self):
        from django.utils import translation

        with translation.override("fa"):
            self.assertEqual(reverse("contact"), "/fa/contact/")


class PersianLocalizationRegressionTests(SiteTestCase):
    """Guards against English UI labels leaking into Persian pages.

    Keeping the list derived from the catalogue means the test also protects
    templates added later: as soon as an English label is present on a Persian
    page the failure names the route and the exact string.
    """

    def _populate(self):
        site = SiteSettings.load()
        site.full_name_fa = "ارسلان"
        site.job_title_fa = "توسعه‌دهنده نرم‌افزار"
        site.hero_eyebrow_fa = "وب‌سایت شخصی · نمونه‌کارها"
        site.hero_title_fa = "ایده‌ها به"
        site.hero_title_accent_fa = "تجربه تبدیل می‌شوند."
        site.hero_lead_fa = "من ارسلان هستم. این گوشه‌ای از اینترنت است."
        site.about_short_fa = "کمی درباره من."
        site.biography_fa = "زندگی‌نامه من."
        site.philosophy_quote_fa = "کنجکاو بمانید."
        site.availability_status_fa = "آماده همکاری"
        site.location_fa = "دورکاری"
        site.footer_note_fa = "با نیت طراحی شده. برای آینده ساخته شده."
        site.meta_description_fa = "وب‌سایت شخصی ارسلان."
        site.save()

        for code, _label in Skill.CATEGORY_CHOICES:
            Skill.objects.create(
                name=f"{code} skill", category=code, proficiency=50, order=1
            )
        Experience.objects.create(
            role="Developer", role_fa="توسعه‌دهنده", is_current=True
        )
        Tag.objects.create(name="Python")
        project = make_project(title="English project", title_fa="پروژه فارسی")
        article = make_article(title="English article", title_fa="نوشته فارسی")
        article.tags.add(Tag.objects.get(name="Python"))
        return project, article

    def _persian_routes(self):
        project, article = self._populate()
        return [
            "/fa/",
            "/fa/about/",
            "/fa/projects/",
            f"/fa/projects/{project.slug}/",
            "/fa/journal/",
            f"/fa/journal/{article.slug}/",
            "/fa/contact/",
        ]

    def test_no_english_ui_labels_on_persian_pages(self):
        labels = [label for label in ENGLISH_UI_LABELS if label not in INTENTIONAL_ENGLISH]
        patterns = whole_word_patterns(labels)
        leaks = []
        for route in self._persian_routes():
            response = self.client.get(route)
            self.assertEqual(response.status_code, 200, route)
            text = visible_text(response.content.decode())
            leaks.extend(
                f"{route}: {label!r}"
                for label, pattern in patterns
                if pattern.search(text)
            )
        self.assertEqual(
            leaks,
            [],
            "English interface text leaked into Persian pages:\n"
            + "\n".join(leaks),
        )

    def test_key_attributes_are_localized(self):
        self._populate()
        response = self.client.get("/fa/")
        self.assertContains(response, 'aria-label="حالت نمایش"')
        self.assertContains(response, "رفتن به محتوای اصلی")

    def test_copy_link_prompt_is_localized(self):
        _project, article = self._populate()
        response = self.client.get(f"/fa/journal/{article.slug}/")
        self.assertContains(response, "data-copy-prompt=\"این پیوند را کپی کنید:\"")

    def test_skill_categories_are_translated(self):
        self._populate()
        response = self.client.get("/fa/about/")
        for key in (
            "skills.cat_languages",
            "skills.cat_backend",
            "skills.cat_frontend",
            "skills.cat_database",
            "skills.cat_tools",
            "skills.cat_design",
            "skills.cat_other",
        ):
            with self.subTest(key=key):
                self.assertContains(response, CATALOG["fa"][key])

    def test_persian_article_cards_use_localized_dates(self):
        make_article(
            title="Dated article",
            published_at=datetime(2026, 11, 16, 12, 0, tzinfo=dt_timezone.utc),
        )
        response = self.client.get("/fa/journal/")
        self.assertContains(response, "۲۰۲۶/۱۱/۱۶")
        self.assertNotContains(response, "Nov")
        self.assertNotContains(response, "نوامبر")

    def test_english_article_cards_keep_english_dates(self):
        make_article(
            title="Dated article",
            published_at=datetime(2026, 11, 16, 12, 0, tzinfo=dt_timezone.utc),
        )
        response = self.client.get("/journal/")
        self.assertContains(response, "Nov 16, 2026")
