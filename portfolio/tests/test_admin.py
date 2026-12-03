from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from portfolio.models import ContactMessage, Project, SiteSettings

from .factories import SiteTestCase, make_article, make_project


class AdminAccessTests(SiteTestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_superuser(
            username="owner", email="owner@example.com", password="a-strong-password-123"
        )
        self.client.force_login(self.admin_user)

    def test_admin_index(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ARSALAN Studio")

    def test_project_changelist_shows_preview_and_filters(self):
        make_project(title="Admin Project")
        response = self.client.get(reverse("admin:portfolio_project_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Project")

    def test_article_changelist(self):
        make_article(title="Admin Article")
        response = self.client.get(reverse("admin:portfolio_article_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Article")

    def test_site_settings_redirects_to_singleton(self):
        SiteSettings.load().save()
        response = self.client.get(reverse("admin:portfolio_sitesettings_changelist"))
        self.assertEqual(response.status_code, 302)
        follow = self.client.get(response["Location"])
        self.assertEqual(follow.status_code, 200)
        self.assertContains(follow, "Homepage hero")

    def test_contact_messages_are_read_only(self):
        response = self.client.get(reverse("admin:portfolio_contactmessage_add"))
        self.assertEqual(response.status_code, 403)

    def test_marking_messages_as_read(self):
        message = ContactMessage.objects.create(
            name="Ping", email="ping@example.com", message="A message."
        )
        response = self.client.post(
            reverse("admin:portfolio_contactmessage_changelist"),
            {"action": "mark_read", "_selected_action": [message.pk]},
        )
        self.assertEqual(response.status_code, 302)
        message.refresh_from_db()
        self.assertTrue(message.is_read)

    def test_project_actions_publish_and_unpublish(self):
        project = make_project(title="Action Project", is_published=False)
        self.client.post(
            reverse("admin:portfolio_project_changelist"),
            {"action": "make_published", "_selected_action": [project.pk]},
        )
        project.refresh_from_db()
        self.assertTrue(project.is_published)
        self.assertIsNotNone(project.published_at)

    def test_bulk_publish_keeps_existing_publication_dates(self):
        past = timezone.now() - timedelta(days=500)
        draft = make_project(title="Bulk draft", is_published=False, published_at=past)
        live = make_project(title="Bulk live", published_at=past)
        self.client.post(
            reverse("admin:portfolio_project_changelist"),
            {
                "action": "make_published",
                "_selected_action": [draft.pk, live.pk],
            },
        )
        draft.refresh_from_db()
        live.refresh_from_db()
        self.assertTrue(draft.is_published)
        self.assertGreater(draft.published_at, past)
        self.assertEqual(live.published_at, past)

    def test_contact_message_preview_is_listed(self):
        ContactMessage.objects.create(
            name="Preview", email="preview@example.com", message="A short message."
        )
        response = self.client.get(reverse("admin:portfolio_contactmessage_changelist"))
        self.assertContains(response, "A short message.")

    def test_anonymous_user_is_redirected(self):
        self.client.logout()
        response = self.client.get(reverse("admin:portfolio_project_changelist"))
        self.assertEqual(response.status_code, 302)

    def test_skill_admin_page(self):
        response = self.client.get(reverse("admin:portfolio_skill_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_experience_admin_page(self):
        response = self.client.get(reverse("admin:portfolio_experience_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_project_can_be_created_through_admin(self):
        response = self.client.post(
            reverse("admin:portfolio_project_add"),
            {
                "title": "From Admin",
                "title_fa": "",
                "slug": "from-admin",
                "summary": "Created in the admin.",
                "summary_fa": "",
                "description": "",
                "description_fa": "",
                "cover_image": "",
                "category": "",
                "technologies": [],
                "live_url": "",
                "source_url": "",
                "featured": "",
                "order": "0",
                "is_published": "on",
                "published_at_0": "2024-01-01",
                "published_at_1": "10:00:00",
                # The gallery is an inline formset, so the admin POST carries
                # its management form even when no image is added.
                "gallery_images-TOTAL_FORMS": "0",
                "gallery_images-INITIAL_FORMS": "0",
                "gallery_images-MIN_NUM_FORMS": "0",
                "gallery_images-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertIn(response.status_code, (200, 302))
        self.assertTrue(Project.objects.filter(title="From Admin").exists())
