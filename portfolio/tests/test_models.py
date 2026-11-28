from datetime import datetime, timedelta
from urllib.parse import quote

from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.utils import timezone, translation

from portfolio.models import (
    Article,
    ContactMessage,
    Experience,
    Project,
    SiteSettings,
    Skill,
    SocialLink,
    Technology,
)

from .factories import SiteTestCase, make_article, make_project


class ProjectModelTests(SiteTestCase):
    def test_slug_is_generated(self):
        project = make_project(title="Hello World")
        self.assertEqual(project.slug, "hello-world")

    def test_slug_is_unique(self):
        first = make_project(title="Same Title")
        second = make_project(title="Same Title")
        self.assertEqual(first.slug, "same-title")
        self.assertEqual(second.slug, "same-title-2")

    def test_published_manager_hides_drafts_and_future_items(self):
        make_project(title="Live", is_published=True)
        make_project(title="Draft", is_published=False)
        make_project(
            title="Scheduled",
            is_published=True,
            published_at=timezone.now() + timedelta(days=3),
        )
        self.assertEqual(Project.objects.published().count(), 1)
        self.assertEqual(Project.objects.count(), 3)

    def test_localized_fields_fall_back_to_base_language(self):
        project = make_project(title="English title", title_fa="عنوان فارسی")
        with translation.override("fa"):
            self.assertEqual(project.display_title, "عنوان فارسی")
        with translation.override("en"):
            self.assertEqual(project.display_title, "English title")

    def test_missing_translation_falls_back(self):
        project = make_project(title="Only English")
        with translation.override("fa"):
            self.assertEqual(project.display_title, "Only English")

    def test_get_absolute_url_uses_language_prefix(self):
        project = make_project(title="Slugged Project")
        self.assertEqual(project.get_absolute_url(), "/projects/slugged-project/")
        with translation.override("fa"):
            self.assertEqual(
                project.get_absolute_url(), "/fa/projects/slugged-project/"
            )

    def test_description_paragraphs(self):
        project = make_project(description="One.\n\nTwo.\n\nThree.")
        self.assertEqual(project.description_paragraphs, ["One.", "Two.", "Three."])

    def test_initial_is_uppercase_first_letter(self):
        project = make_project(title="aurora")
        self.assertEqual(project.initial, "A")


class ArticleModelTests(SiteTestCase):
    def test_reading_time_is_at_least_one_minute(self):
        article = make_article(body="short")
        self.assertGreaterEqual(article.reading_minutes, 1)

    def test_reading_time_scales_with_length(self):
        article = make_article(body=" ".join(["word"] * 600))
        self.assertGreaterEqual(article.reading_minutes, 3)

    def test_drafts_are_not_published(self):
        make_article(title="Draft", is_published=False)
        self.assertEqual(Article.objects.published().count(), 0)

    def test_slug_is_unique(self):
        first = make_article(title="Repeated")
        second = make_article(title="Repeated")
        self.assertNotEqual(first.slug, second.slug)


class SiteSettingsTests(SiteTestCase):
    def test_load_returns_unsaved_defaults_when_missing(self):
        settings_obj = SiteSettings.load()
        self.assertIsNone(settings_obj.pk)
        self.assertEqual(settings_obj.brand_name, "ARSALAN")
        self.assertTrue(settings_obj.display_hero_title)

    def test_singleton_is_enforced(self):
        first = SiteSettings.load()
        first.save()
        second = SiteSettings(brand_name="Updated")
        second.save()
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SiteSettings.objects.get().pk, 1)
        self.assertEqual(SiteSettings.objects.get().brand_name, "Updated")

    def test_social_links_are_ordered(self):
        site = SiteSettings.load()
        site.save()
        SocialLink.objects.create(site=site, platform="github", url="https://example.com", order=2)
        SocialLink.objects.create(site=site, platform="x", url="https://example.com", order=1)
        self.assertEqual([link.platform for link in site.social_links.all()], ["x", "github"])

    def test_philosophy_lines(self):
        site = SiteSettings.load()
        site.philosophy_quote = "Line one.\nLine two."
        self.assertEqual(site.philosophy_lines, ["Line one.", "Line two."])


class MiscModelTests(SiteTestCase):
    def test_technology_slug(self):
        technology = Technology.objects.create(name="Vanilla JS")
        self.assertEqual(technology.slug, "vanilla-js")

    def test_contact_message_string(self):
        message = ContactMessage.objects.create(
            name="Alex", email="alex@example.com", message="Hello there."
        )
        self.assertIn("Alex", str(message))

    def test_experience_period_is_current(self):
        entry = Experience.objects.create(role="Developer", is_current=True)
        self.assertIn("Present", entry.period)

    def test_experience_falls_back_to_english(self):
        entry = Experience(role="Developer", role_fa="توسعه‌دهنده")
        with translation.override("fa"):
            self.assertEqual(entry.display_role, "توسعه‌دهنده")
        with translation.override("en"):
            self.assertEqual(entry.display_role, "Developer")

    def test_experience_period_is_localized(self):
        entry = Experience.objects.create(
            role="Developer", start_date=datetime(2020, 5, 1).date(), is_current=True
        )
        with translation.override("en"):
            self.assertIn("Present", entry.period)
            self.assertIn("May 2020", entry.period)
        with translation.override("fa"):
            self.assertIn("اکنون", entry.period)
            self.assertIn("۲۰۲۰/۰۵", entry.period)

    def test_site_settings_cannot_be_deleted(self):
        site = SiteSettings.load()
        with self.assertRaises(ProtectedError):
            site.delete()


class SlugLengthTests(SiteTestCase):
    def test_project_slug_fits_the_column(self):
        project = make_project(title="Very long title " * 20)
        self.assertLessEqual(len(project.slug), 160)

    def test_article_slug_fits_the_column(self):
        article = make_article(title="Very long title " * 20)
        self.assertLessEqual(len(article.slug), 200)

    def test_taxonomy_slug_fits_the_column(self):
        technology = Technology.objects.create(name="A technology " * 20)
        self.assertLessEqual(len(technology.slug), 90)

    def test_long_duplicate_slugs_stay_unique(self):
        first = make_project(title="Repeated long title " * 20)
        second = make_project(title="Repeated long title " * 20)
        self.assertNotEqual(first.slug, second.slug)
        self.assertLessEqual(len(second.slug), 160)

    def test_unicode_slugs_are_preserved(self):
        project = make_project(title="سلام دنیا")
        self.assertEqual(project.slug, "سلام-دنیا")
        self.assertIn(quote(project.slug), project.get_absolute_url())

    def test_unicode_duplicate_slugs_stay_unique(self):
        first = make_project(title="سلام دنیا")
        second = make_project(title="سلام دنیا")
        self.assertNotEqual(first.slug, second.slug)
        self.assertTrue(second.slug.startswith("سلام-دنیا"))


class PublishingWorkflowTests(SiteTestCase):
    def test_new_item_gets_a_publication_date(self):
        project = make_project(published_at=None)
        project.refresh_from_db()
        self.assertIsNotNone(project.published_at)

    def test_publishing_an_old_draft_stamps_now(self):
        past = timezone.now() - timedelta(days=120)
        project = make_project(
            title="Old draft", is_published=False, published_at=past
        )
        project.is_published = True
        project.save()
        project.refresh_from_db()
        self.assertGreater(project.published_at, past + timedelta(days=1))

    def test_publishing_keeps_an_intentional_future_schedule(self):
        future = timezone.now() + timedelta(days=7)
        article = make_article(
            title="Scheduled", is_published=False, published_at=future
        )
        article.is_published = True
        article.save()
        article.refresh_from_db()
        self.assertEqual(article.published_at, future)

    def test_editing_a_published_item_keeps_its_date(self):
        original = timezone.now() - timedelta(days=30)
        project = make_project(title="Live", published_at=original)
        project.title = "Live, updated"
        project.save()
        project.refresh_from_db()
        self.assertEqual(project.published_at, original)

    def test_bulk_publish_preserves_existing_dates(self):
        past = timezone.now() - timedelta(days=400)
        draft = make_project(title="Draft", is_published=False, published_at=past)
        live = make_project(title="Live", published_at=past)
        updated = Project.publish(Project.objects.all())
        draft.refresh_from_db()
        live.refresh_from_db()
        self.assertEqual(updated, 1)
        self.assertGreater(draft.published_at, past)
        self.assertEqual(live.published_at, past)


class SkillValidationTests(SiteTestCase):
    def test_proficiency_above_hundred_is_rejected(self):
        with self.assertRaises(ValidationError):
            Skill(name="Too high", category="backend", proficiency=140).full_clean()

    def test_negative_proficiency_is_rejected(self):
        with self.assertRaises(ValidationError):
            Skill(name="Negative", category="backend", proficiency=-5).full_clean()

    def test_valid_proficiency_passes(self):
        Skill(name="Fine", category="backend", proficiency=100).full_clean()
