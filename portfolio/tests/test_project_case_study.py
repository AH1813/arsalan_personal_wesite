"""Project case studies: optional sections, gallery, bilingual content and SEO.

The three real projects only carry the fields that are actually known, so the
tests below are the contract for what a project page does when information is
missing: it hides the section instead of inventing copy.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from django.template.loader import render_to_string
from django.test import override_settings
from django.urls import reverse
from django.utils import translation

from portfolio.models import ProjectImage
from portfolio.validators import validate_image_content, validate_image_size

from .factories import SiteTestCase, make_project
from .test_uploads import image_bytes, upload


def structured_data(body: str) -> dict:
    match = re.search(
        r'<script type="application/ld\+json">\s*(.*?)\s*</script>', body, re.S
    )
    assert match, "no JSON-LD block found"
    return json.loads(match.group(1))


class ProjectCaseStudyModelTests(SiteTestCase):
    def test_optional_fields_default_to_empty(self):
        project = make_project()
        self.assertEqual(project.display_problem, "")
        self.assertEqual(project.display_challenges, "")
        self.assertEqual(project.display_status, "")
        self.assertEqual(project.feature_lines, [])

    def test_features_are_split_per_line_and_ignore_bullets(self):
        project = make_project(features="Accounts and login\n\n- Search\n  • Export\n")
        self.assertEqual(project.feature_lines, ["Accounts and login", "Search", "Export"])

    def test_problem_and_challenges_split_on_blank_lines(self):
        project = make_project(
            problem="The problem.\n\nWhy it mattered.",
            challenges="A difficult part.\n\nHow it was solved.",
        )
        self.assertEqual(project.problem_paragraphs, ["The problem.", "Why it mattered."])
        self.assertEqual(
            project.challenge_paragraphs, ["A difficult part.", "How it was solved."]
        )

    def test_persian_fields_are_used_when_present(self):
        project = make_project(
            problem="English problem",
            problem_fa="مسئله فارسی",
            status="Live",
            status_fa="منتشر شده",
        )
        with translation.override("fa"):
            self.assertEqual(project.display_problem, "مسئله فارسی")
            self.assertEqual(project.display_status, "منتشر شده")
            self.assertEqual(project.localized_language("problem"), "fa")

    def test_missing_persian_translation_reports_english(self):
        project = make_project(problem="English only")
        with translation.override("fa"):
            self.assertEqual(project.display_problem, "English only")
            self.assertEqual(project.localized_language("problem"), "en")

    def test_gallery_alt_text_falls_back_to_caption_then_title(self):
        project = make_project(title="Face Recognition AI")
        image = ProjectImage(project=project, image="projects/gallery/shot.png")
        self.assertEqual(image.display_alt_text, "Face Recognition AI")
        image.caption = "Recognising a visitor"
        self.assertEqual(image.display_alt_text, "Recognising a visitor")
        image.alt_text = "Dashboard with a recognised face"
        self.assertEqual(image.display_alt_text, "Dashboard with a recognised face")
        image.alt_text_fa = "داشبورد با چهره شناسایی‌شده"
        with translation.override("fa"):
            self.assertEqual(image.display_alt_text, "داشبورد با چهره شناسایی‌شده")

    def test_gallery_images_keep_the_upload_validators(self):
        field = ProjectImage._meta.get_field("image")
        self.assertIn(validate_image_content, field.validators)
        self.assertIn(validate_image_size, field.validators)


class ProjectDetailCaseStudyTests(SiteTestCase):
    def test_every_provided_section_is_rendered(self):
        project = make_project(
            title="Case Study Project",
            summary="A short summary.",
            description="What it is.\n\nHow it works.",
            problem="A real problem it solves.",
            features="Feature one\nFeature two",
            challenges="A difficult part.",
            status="Live and maintained",
            live_url="https://example.com/live",
            source_url="https://example.com/source",
        )
        body = self.client.get(project.get_absolute_url()).content.decode()

        self.assertIn("Case Study Project", body)
        self.assertIn("A short summary.", body)
        for heading in (
            "Overview",
            "Problem &amp; purpose",
            "Main features",
            "Challenges &amp; solutions",
            "Outcome &amp; status",
        ):
            self.assertIn(heading, body)
        self.assertIn("What it is.", body)
        self.assertIn("A real problem it solves.", body)
        self.assertIn("<li>Feature one</li>", body)
        self.assertIn("<li>Feature two</li>", body)
        self.assertIn("A difficult part.", body)
        self.assertIn("Live and maintained", body)

        for url in ("https://example.com/live", "https://example.com/source"):
            self.assertIn(f'href="{url}"', body)
        self.assertIn('rel="noopener noreferrer"', body)
        self.assertIn('target="_blank"', body)

    def test_optional_sections_are_hidden_when_empty(self):
        project = make_project(title="Minimal Project")
        body = self.client.get(project.get_absolute_url()).content.decode()
        for heading in (
            "Problem &amp; purpose",
            "Main features",
            "Challenges &amp; solutions",
            "Outcome &amp; status",
            "Gallery",
        ):
            self.assertNotIn(heading, body)
        # No invented links either.
        self.assertNotIn("Live demo", body)
        self.assertNotIn("Source code", body)

    def test_project_without_media_gets_a_monogram_placeholder(self):
        project = make_project(title="Alpha Project", cover_image="")
        body = self.client.get(project.get_absolute_url()).content.decode()
        self.assertIn("detail-placeholder", body)
        self.assertIn('<span class="media-letter">A</span>', body)
        self.assertNotIn("<img", body)

    def test_empty_description_shows_the_placeholder_notice(self):
        project = make_project(title="Bare Project", description="")
        response = self.client.get(project.get_absolute_url())
        self.assertContains(response, "placeholder")

    def test_persian_case_study_uses_persian_content_and_labels(self):
        project = make_project(
            title="English title",
            title_fa="پروژه فارسی",
            summary="English summary",
            summary_fa="خلاصه فارسی",
            description="English body",
            description_fa="متن فارسی",
            problem="English problem",
            problem_fa="مسئله فارسی",
            features="English feature",
            features_fa="ویژگی فارسی",
            challenges="English challenge",
            challenges_fa="چالش فارسی",
            status="English status",
            status_fa="وضعیت فارسی",
        )
        response = self.client.get(f"/fa/projects/{project.slug}/")
        self.assertEqual(response.status_code, 200)
        for text in (
            "پروژه فارسی",
            "خلاصه فارسی",
            "متن فارسی",
            "مسئله فارسی",
            "ویژگی فارسی",
            "چالش فارسی",
            "وضعیت فارسی",
            "مسئله و هدف",
            "ویژگی‌های اصلی",
            "چالش‌ها و راه‌حل‌ها",
            "نتیجه و وضعیت",
        ):
            self.assertContains(response, text)
        for english in ("English problem", "English feature", "English challenge"):
            self.assertNotContains(response, english)

    def test_english_fallback_is_marked_as_english_on_persian_pages(self):
        project = make_project(
            title="Only English",
            summary="English summary",
            problem="English problem",
        )
        body = self.client.get(f"/fa/projects/{project.slug}/").content.decode()
        self.assertIn('class="case-study-section" lang="en" dir="ltr"', body)
        self.assertIn('lang="en" dir="ltr">Only English</h1>', body)

    def test_persian_sections_are_marked_as_persian(self):
        project = make_project(
            title="Project",
            title_fa="پروژه",
            problem="English problem",
            problem_fa="مسئله فارسی",
        )
        body = self.client.get(f"/fa/projects/{project.slug}/").content.decode()
        self.assertIn('lang="fa" dir="rtl"', body)


class ProjectGalleryRenderingTests(SiteTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = Path(tempfile.mkdtemp(prefix="project-gallery-"))
        cls.addClassCleanup(shutil.rmtree, cls.media_root, True)
        cls.media_override = override_settings(MEDIA_ROOT=str(cls.media_root))
        cls.media_override.enable()
        cls.addClassCleanup(cls.media_override.disable)

    def make_gallery(self, count: int = 2):
        project = make_project(title="Gallery Project")
        for index in range(count):
            ProjectImage.objects.create(
                project=project,
                image=upload(image_bytes(), name=f"shot-{index}.png"),
                alt_text=f"Screen {index + 1}",
                caption=f"Caption {index + 1}",
                order=index,
            )
        return project

    def test_gallery_images_render_with_alt_captions_and_links(self):
        project = self.make_gallery(2)
        response = self.client.get(project.get_absolute_url())
        body = response.content.decode()
        self.assertContains(response, "Gallery")
        self.assertIn('class="gallery-grid"', body)
        self.assertEqual(body.count('class="gallery-link"'), 2)
        self.assertIn('alt="Screen 1"', body)
        self.assertIn("Caption 1", body)
        self.assertIn('aria-label="View image 1 of 2"', body)
        self.assertIn('aria-label="View image 2 of 2"', body)
        for image in project.gallery_images.all():
            self.assertIn(image.image.url, body)

    def test_gallery_links_are_local_and_not_javascript(self):
        project = self.make_gallery(1)
        body = self.client.get(project.get_absolute_url()).content.decode()
        self.assertNotIn('href="javascript:', body)
        gallery = body.split('class="gallery-grid"', 1)[1]
        self.assertNotIn('target="_blank"', gallery.split("</section>", 1)[0])

    def test_gallery_has_no_images_when_none_are_uploaded(self):
        project = make_project(title="No Gallery")
        response = self.client.get(project.get_absolute_url())
        self.assertNotContains(response, "gallery-grid")

    def test_persian_gallery_labels_and_digits(self):
        project = self.make_gallery(2)
        response = self.client.get(f"/fa/projects/{project.slug}/")
        self.assertContains(response, "گالری")
        self.assertContains(response, "مشاهده تصویر ۱ از ۲")


class ProjectMetadataTests(SiteTestCase):
    def test_metadata_is_specific_to_the_project(self):
        project = make_project(
            title="City Market",
            summary="A Django-based online grocery storefront.",
            source_url="https://example.com/src",
        )
        response = self.client.get(project.get_absolute_url(), {"utm": "campaign"})
        body = response.content.decode()
        self.assertIn("<title>City Market —", body)
        self.assertIn(
            '<meta name="description" content="A Django-based online grocery storefront.">',
            body,
        )
        self.assertIn('<meta property="og:title" content="City Market —', body)
        self.assertIn(
            '<meta property="og:description" content="A Django-based online grocery storefront.">',
            body,
        )
        self.assertIn('<meta name="twitter:title" content="City Market —', body)
        self.assertIn(
            '<link rel="canonical" href="http://testserver/projects/city-market/">',
            body,
        )
        self.assertIn(
            '<meta property="og:url" content="http://testserver/projects/city-market/">',
            body,
        )
        canonical = body.split('rel="canonical" href="', 1)[1].split('"', 1)[0]
        self.assertEqual(canonical, "http://testserver/projects/city-market/")
        self.assertIn('hreflang="fa"', body)
        self.assertIn('hreflang="en"', body)

    def test_structured_data_describes_the_project(self):
        from portfolio.models import Technology

        project = make_project(
            title="Face Recognition AI",
            summary="Recognition with OpenCV.",
            description="Detects and recognises faces.",
            source_url="https://example.com/source",
        )
        project.technologies.add(Technology.objects.create(name="OpenCV"))
        body = self.client.get(project.get_absolute_url()).content.decode()
        data = structured_data(body)
        self.assertEqual(data["@type"], "CreativeWork")
        self.assertEqual(data["name"], "Face Recognition AI")
        self.assertEqual(data["description"], "Recognition with OpenCV.")
        self.assertEqual(data["codeRepository"], "https://example.com/source")
        self.assertEqual(data["keywords"], "OpenCV")
        self.assertEqual(data["inLanguage"], "en")
        self.assertEqual(
            data["url"], f"http://testserver{project.get_absolute_url()}"
        )

    def test_structured_data_escapes_quotes_and_backslashes(self):
        project = make_project(title='A "quoted" \\ project', summary="Line one.")
        body = self.client.get(project.get_absolute_url()).content.decode()
        data = structured_data(body)
        self.assertEqual(data["name"], 'A "quoted" \\ project')


class ProjectOverviewTests(SiteTestCase):
    def test_featured_lead_has_a_label_and_is_not_repeated(self):
        project = make_project(title="Featured Work", featured=True)
        make_project(title="Another Work")
        response = self.client.get(reverse("project_list"))
        self.assertContains(response, "Featured project")
        self.assertContains(response, "featured-label")
        self.assertEqual(
            response.content.decode().count(f'href="{project.get_absolute_url()}"'), 1
        )

    def test_persian_featured_label(self):
        make_project(title="Featured Work", featured=True)
        response = self.client.get("/fa/projects/")
        self.assertContains(response, "پروژه ویژه")

    def test_card_limits_technology_tags_and_counts_the_rest(self):
        from portfolio.models import Technology

        project = make_project(title="Many Technologies")
        for index in range(6):
            project.technologies.add(Technology.objects.create(name=f"Tech {index}"))
        html = render_to_string(
            "partials/project_card.html", {"project": project, "index": 1}
        )
        self.assertEqual(html.count('class="tag tag-tech"'), 4)
        self.assertIn("+2", html)
