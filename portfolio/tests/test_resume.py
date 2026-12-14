"""Tests for the bilingual résumé page and the generated PDFs."""

from __future__ import annotations

import json
import re

from django.utils import translation
from reportlab.lib.enums import TA_RIGHT
from reportlab.platypus import Paragraph

from portfolio.i18n import translate
from portfolio.models import Experience, SiteSettings, Skill
from portfolio.resume import build_resume
from portfolio.resume_pdf import (
    build_resume_pdf,
    build_story,
    shape_text,
    text_runs,
)

from .factories import SiteTestCase, make_project


def configure_site(**overrides) -> SiteSettings:
    """Persist the singleton with real (non-placeholder) résumé content."""
    site = SiteSettings.load()
    defaults = {
        "brand_name": "ARSALAN",
        "full_name": "Arsalan",
        "full_name_fa": "ارسلان",
        "job_title": "Software Developer",
        "job_title_fa": "توسعه‌دهنده نرم‌افزار",
        "biography": (
            "I build Django applications with a focus on accessibility.\n\n"
            "I am currently studying computer technology."
        ),
        "biography_fa": (
            "برنامه‌های جنگو با تمرکز بر دسترس‌پذیری می‌سازم.\n\n"
            "اکنون در حال مطالعه فناوری رایانه هستم."
        ),
        "email": "hello@example.com",
        "phone": "",
        "location": "Remote",
        "location_fa": "دورکاری",
        "availability_status": "Open to new projects",
        "availability_status_fa": "آماده همکاری در پروژه‌های جدید",
    }
    defaults.update(overrides)
    for field, value in defaults.items():
        setattr(site, field, value)
    site.save()
    return site


def page_count(pdf: bytes) -> int:
    """Count page objects in the (uncompressed) PDF object structure."""
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf))


class ResumePageTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        self.site = configure_site()
        Skill.objects.create(
            name="Python", name_fa="پایتون", category="languages", proficiency=90
        )
        Experience.objects.create(
            kind="education",
            role="Computer & Technology Studies",
            role_fa="مطالعات رایانه و فناوری",
        )
        self.project = make_project(
            title="City Market",
            summary="A Django grocery storefront.",
            featured=True,
        )

    def test_english_page_renders_the_database(self):
        response = self.client.get("/resume/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'lang="en"')
        self.assertContains(response, 'dir="ltr"')
        self.assertContains(response, "Arsalan")
        self.assertContains(response, "Software Developer")
        self.assertContains(response, "Python")
        self.assertContains(response, "City Market")
        self.assertContains(response, "Computer &amp; Technology Studies")
        self.assertContains(response, "/resume/download/")

    def test_persian_page_is_rtl_with_translated_content(self):
        response = self.client.get("/fa/resume/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'dir="rtl"')
        self.assertContains(response, "ارسلان")
        self.assertContains(response, "پایتون")
        self.assertContains(response, translate("resume.skills", "fa"))
        self.assertContains(response, "/fa/resume/download/")

    def test_resume_page_is_in_the_navigation(self):
        response = self.client.get("/")
        self.assertContains(response, 'href="/resume/"')
        self.assertContains(response, translate("nav.resume", "en"))

    def test_page_has_canonical_hreflang_and_viewport_metadata(self):
        response = self.client.get("/resume/")
        self.assertContains(response, 'rel="canonical"')
        self.assertContains(response, 'hreflang="fa"')
        self.assertContains(response, 'hreflang="en"')
        self.assertContains(response, "/fa/resume/")
        self.assertContains(response, translate("resume.lead", "en"))

    def test_structured_data_is_a_profile_page(self):
        response = self.client.get("/resume/")
        blocks = re.findall(
            r'<script type="application/ld\+json">(.*?)</script>',
            response.content.decode(),
            flags=re.S,
        )
        self.assertTrue(blocks)
        data = json.loads(blocks[-1])
        self.assertEqual(data["@type"], "ProfilePage")
        self.assertEqual(data["mainEntity"]["name"], "Arsalan")
        self.assertEqual(data["mainEntity"]["jobTitle"], "Software Developer")
        self.assertEqual(data["mainEntity"]["email"], "hello@example.com")
        self.assertEqual(data["inLanguage"], "en")

    def test_admin_changes_appear_on_the_page(self):
        self.site.job_title = "Django Developer"
        self.site.save()
        Skill.objects.create(name="HTMX", category="frontend")
        response = self.client.get("/resume/")
        self.assertContains(response, "Django Developer")
        self.assertContains(response, "HTMX")

    def test_admin_changes_appear_in_persian(self):
        self.site.job_title_fa = "برنامه‌نویس جنگو"
        self.site.save()
        response = self.client.get("/fa/resume/")
        self.assertContains(response, "برنامه‌نویس جنگو")

    def test_user_provided_text_is_escaped(self):
        self.site.full_name = '<script>alert("x")</script> & Co'
        self.site.save()
        response = self.client.get("/resume/")
        self.assertNotContains(response, '<script>alert("x")</script>')
        self.assertContains(response, "&lt;script&gt;")

    def test_missing_optional_fields_are_handled(self):
        self.site.email = ""
        self.site.phone = ""
        self.site.location = ""
        self.site.availability_status = ""
        self.site.save()
        response = self.client.get("/resume/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, translate("resume.contact_empty", "en"))
        self.assertEqual(self.client.get("/resume/download/").status_code, 200)

    def test_empty_resume_shows_an_empty_state(self):
        for field in (
            "biography",
            "biography_fa",
            "about_short",
            "about_short_fa",
            "hero_lead",
            "hero_lead_fa",
        ):
            setattr(self.site, field, "")
        self.site.save()
        Skill.objects.all().delete()
        Experience.objects.all().delete()
        self.project.delete()

        response = self.client.get("/resume/")
        self.assertContains(response, translate("resume.empty", "en"))

    def test_sitemap_lists_both_resume_pages(self):
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("/resume/", body)
        self.assertIn("/fa/resume/", body)


class ResumeSelectionTests(SiteTestCase):
    """The CV must not claim employment or achievements that were not entered."""

    def setUp(self):
        super().setUp()
        configure_site()

    def section_keys(self, language="en"):
        return [section.key for section in build_resume(language).sections]

    def test_no_work_section_without_work_entries(self):
        Experience.objects.create(kind="project", role="City Market")
        self.assertNotIn("experience", self.section_keys())

    def test_personal_projects_are_never_labelled_as_employment(self):
        Experience.objects.create(kind="project", role="Face Recognition AI")
        # A personal project never creates a work-experience section.
        self.assertNotIn("experience", self.section_keys())

    def test_work_entries_create_a_work_section(self):
        Experience.objects.create(kind="work", role="Junior Developer")
        self.assertIn("experience", self.section_keys())

    def test_featured_projects_are_the_selection(self):
        make_project(title="Selected one", featured=True)
        make_project(title="Not selected", featured=False)
        section = next(
            section for section in build_resume("en").sections if section.key == "projects"
        )
        self.assertEqual([entry.title for entry in section.entries], ["Selected one"])

    def test_skills_are_grouped_by_category(self):
        Skill.objects.create(name="Django", category="backend")
        Skill.objects.create(name="Python", category="languages")
        section = next(
            section for section in build_resume("en").sections if section.key == "skills"
        )
        titles = [group.title for group in section.groups]
        self.assertIn("Backend", titles)
        self.assertIn(translate("skills.cat_languages", "en"), titles)

    def test_persian_section_headings_are_translated(self):
        Skill.objects.create(name="Python", name_fa="پایتون", category="languages")
        headings = [section.heading for section in build_resume("fa").sections]
        self.assertIn(translate("resume.summary", "fa"), headings)
        self.assertIn(translate("resume.skills", "fa"), headings)

    def test_placeholder_biography_is_not_printed(self):
        site = SiteSettings.load()
        site.biography = "Your biography goes here. Replace it in the admin."
        site.biography_fa = "زندگی‌نامه‌تان اینجا قرار می‌گیرد."
        site.about_short = ""
        site.hero_lead = "I build accessible web applications."
        site.save()
        section = next(
            section for section in build_resume("en").sections if section.key == "summary"
        )
        self.assertEqual(section.paragraphs, ("I build accessible web applications.",))


class ResumePdfTests(SiteTestCase):
    def setUp(self):
        super().setUp()
        self.site = configure_site()
        Skill.objects.create(name="Python", category="languages", proficiency=90)
        make_project(title="City Market", summary="A Django grocery storefront.", featured=True)

    def pdf(self, path="/resume/download/"):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200, response.content[:400])
        return response

    def test_english_pdf_response_and_headers(self):
        response = self.pdf()
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("arsalan-resume-en.pdf", response["Content-Disposition"])
        self.assertEqual(response["Content-Language"], "en")
        self.assertEqual(response["Cache-Control"], "no-store, max-age=0")
        # A4 portrait, and the font is embedded rather than referenced.
        self.assertIn(b"595.27", response.content)
        self.assertIn(b"841.88", response.content)
        self.assertIn(b"Vazirmatn", response.content)
        self.assertFalse(
            b"Helvetica" in response.content,
            "the PDF must only embed the bundled Persian/Latin font",
        )

    def test_persian_pdf_is_language_specific_and_uses_the_persian_font(self):
        response = self.pdf("/fa/resume/download/")
        self.assertIn("arsalan-resume-fa.pdf", response["Content-Disposition"])
        self.assertEqual(response["Content-Language"], "fa")
        self.assertIn(b"Vazirmatn", response.content)
        self.assertFalse(
            b"Helvetica" in response.content,
            "the Persian PDF must not fall back to a Latin-only font",
        )

    def test_filename_cannot_contain_user_characters(self):
        self.site.full_name = "../../Arsalan / Hacker"
        self.site.save()
        response = self.pdf()
        header = response["Content-Disposition"]
        filename = header.split('filename="', 1)[1].rstrip('"')
        self.assertEqual(filename, "arsalan-hacker-resume-en.pdf")
        self.assertNotIn("/", filename)

    def test_pdf_is_regenerated_from_current_data(self):
        before = build_resume_pdf(build_resume("en"))
        self.site.job_title = "Django Developer"
        self.site.save()
        Skill.objects.create(name="HTMX", category="frontend")

        after_resume = build_resume("en")
        self.assertEqual(after_resume.headline, "Django Developer")
        runs = text_runs(build_story(after_resume))
        self.assertIn("Django Developer", runs)
        self.assertTrue(any("HTMX" in run for run in runs))
        self.assertNotEqual(before, build_resume_pdf(after_resume))

    def test_persian_text_is_shaped_and_joined(self):
        shaped = shape_text("می‌سازم", "fa")
        # Joined presentation forms, not isolated letters.
        self.assertTrue(any("\ufe70" <= char <= "\ufeff" for char in shaped))
        self.assertNotIn("\u06cc", shaped)  # the base Persian yeh is gone
        self.assertNotIn("\u0645", shaped)  # the base meem is gone too
        # bidi puts the visual order right to left: "بب" becomes final + initial.
        joining = shape_text("بب", "fa")
        self.assertEqual(joining[0], "\ufe90")  # final form of beh
        self.assertEqual(joining[1], "\ufe91")  # initial form of beh

    def test_persian_pdf_paragraphs_are_right_aligned(self):
        story = build_story(build_resume("fa"))
        paragraphs = [item for item in story if isinstance(item, Paragraph)]
        self.assertTrue(paragraphs)
        self.assertEqual(paragraphs[0].style.alignment, TA_RIGHT)
        self.assertIn("\ufe70", "".join(chr(c) for c in range(0xFE70, 0xFEFF)))
        self.assertTrue(
            any("\ufe70" <= char <= "\ufeff" for char in paragraphs[0].text),
            "the Persian name should be drawn with contextual glyphs",
        )

    def test_latin_resume_paragraphs_stay_left_to_right(self):
        story = build_story(build_resume("en"))
        paragraphs = [item for item in story if isinstance(item, Paragraph)]
        self.assertEqual(paragraphs[0].text, "Arsalan")
        self.assertEqual(shape_text("City Market", "en"), "City Market")

    def test_long_resume_breaks_across_pages(self):
        for index in range(28):
            Experience.objects.create(
                kind="certificate",
                role=f"Course {index}",
                description="A long paragraph about what the course covered.\n\nAnd a second paragraph.",
            )
        response = self.pdf()
        self.assertGreaterEqual(page_count(response.content), 2)

    def test_missing_optional_fields_still_produce_a_pdf(self):
        self.site.email = ""
        self.site.phone = ""
        self.site.location = ""
        self.site.location_fa = ""
        self.site.availability_status = ""
        self.site.availability_status_fa = ""
        self.site.save()
        response = self.pdf()
        self.assertTrue(response.content.startswith(b"%PDF"))
        resume = build_resume("en")
        self.assertEqual(resume.contact, ())

    def test_pdf_escapes_markup_in_user_text(self):
        self.site.full_name = "<b>Arsalan</b> & Co"
        self.site.job_title = "Developer <script>"
        self.site.save()
        runs = text_runs(build_story(build_resume("en")))
        self.assertIn("&lt;b&gt;Arsalan&lt;/b&gt; &amp; Co", runs)
        # It still renders: the escaped markers are not treated as markup.
        self.assertTrue(self.pdf().content.startswith(b"%PDF"))

    def test_empty_resume_still_generates_a_pdf(self):
        for field in ("biography", "biography_fa", "about_short", "about_short_fa",
                      "hero_lead", "hero_lead_fa"):
            setattr(self.site, field, "")
        self.site.save()
        Skill.objects.all().delete()
        self.assertTrue(self.pdf().content.startswith(b"%PDF"))


class ShapingUnitTests(SiteTestCase):
    def test_zwnj_prevents_joining(self):
        without = shape_text("میسازم", "fa")
        with_zwnj = shape_text("می‌سازم", "fa")
        self.assertNotEqual(without, with_zwnj)

    def test_persian_digits_survive_shaping(self):
        self.assertEqual(shape_text("۱۲۳", "fa"), "۱۲۳")

    def test_shaping_leaves_latin_untouched(self):
        with translation.override("fa"):
            self.assertEqual(shape_text("Django 5.2", "fa"), "Django 5.2")


class MissingSiteSettingsTests(SiteTestCase):
    """The résumé must survive a database whose settings row was never saved.

    ``SiteSettings.load()`` falls back to an unsaved instance; querying its
    ``social_links`` reverse manager used to raise
    ValueError: "'SiteSettings' instance needs to have a primary key value…"
    and turned /resume/ and /fa/resume/ into a 500.
    """

    def setUp(self):
        super().setUp()
        # The model protects its own delete(); the queryset bulk delete models a
        # database that has never had the singleton row at all.
        SiteSettings.objects.all().delete()
        Skill.objects.create(name="Python", category="languages")
        make_project(title="City Market", featured=True)

    def test_settings_row_is_really_absent(self):
        self.assertFalse(SiteSettings.objects.exists())
        self.assertFalse(SiteSettings.load().pk)

    def test_english_page_renders_without_settings(self):
        response = self.client.get("/resume/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Python")
        self.assertContains(response, "City Market")

    def test_persian_page_renders_without_settings(self):
        response = self.client.get("/fa/resume/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'dir="rtl"')

    def test_pdf_downloads_without_settings(self):
        for url in ("/resume/download/", "/fa/resume/download/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Content-Type"], "application/pdf")
                self.assertTrue(response.content.startswith(b"%PDF"))

    def test_no_contact_details_are_invented_without_settings(self):
        for language in ("en", "fa"):
            with self.subTest(language=language):
                with translation.override(language):
                    resume = build_resume(language)
                    # Nothing that looks like a real address, phone number or
                    # link is printed, and the model's default location and
                    # availability strings are not passed off as entered data.
                    self.assertEqual(resume.contact, ())
                    self.assertEqual(resume.links, ())
                    runs = " ".join(text_runs(build_story(resume)))
                    self.assertNotIn("Remote \u00b7 worldwide", runs)
                    self.assertNotIn("Open to new projects", runs)

    def test_links_are_empty_when_the_settings_row_has_no_social_links(self):
        site = configure_site()
        self.assertEqual(site.social_links.count(), 0)
        self.assertEqual(build_resume("en").links, ())


class BulletDirectionTests(SiteTestCase):
    """Bullets are part of the shaped string, so RTL puts them on the right."""

    def setUp(self):
        super().setUp()
        configure_site()
        self.project = make_project(
            title="City Market",
            title_fa="بازار شهر",
            summary="A Django grocery storefront.",
            summary_fa="یک فروشگاه مواد غذایی با جنگو.",
            description="First paragraph.\n\nSecond paragraph.",
            description_fa="پاراگراف نخست.\n\nپاراگراف دوم.",
            featured=True,
        )

    def test_persian_entry_bullets_sit_at_the_right_edge(self):
        runs = text_runs(build_story(build_resume("fa")))
        # Lines that fall back to untranslated English stay LTR on purpose;
        # only the Persian lines are expected to start at the right edge.
        # Shaped Persian is drawn with the Unicode presentation forms
        # (U+FB50–U+FEFF), so the check looks for those as well as the base
        # Arabic block: scanning only U+0600–U+06FF missed every shaped line.
        def is_persian(char: str) -> bool:
            return (
                "\u0600" <= char <= "\u06ff"
                or "\ufb50" <= char <= "\ufdff"
                or "\ufe70" <= char <= "\ufeff"
            )

        bullet_runs = [
            run for run in runs if "\u2022" in run and any(is_persian(ch) for ch in run)
        ]
        self.assertTrue(bullet_runs, "the Persian PDF should draw bulleted lines")
        for run in bullet_runs:
            self.assertTrue(
                run.rstrip().endswith("\u2022"),
                f"bullet stranded on the left: {run!r}",
            )

    def test_english_entry_bullets_stay_on_the_left(self):
        runs = text_runs(build_story(build_resume("en")))
        bullet_runs = [run for run in runs if "\u2022" in run]
        self.assertTrue(bullet_runs)
        for run in bullet_runs:
            self.assertTrue(run.startswith("\u2022"), run)
