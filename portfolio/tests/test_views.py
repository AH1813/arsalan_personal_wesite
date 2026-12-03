from datetime import timedelta

from django import forms
from django.template.loader import render_to_string
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from portfolio.models import ArticleCategory, ContactMessage, Tag

from .factories import SiteTestCase, contact_payload, make_article, make_project


class HomeViewTests(SiteTestCase):
    def test_home_is_public(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portfolio/home.html")

    def test_home_shows_only_published_work(self):
        make_project(title="Live Project")
        make_project(title="Hidden Project", is_published=False)
        make_article(title="Live Article")
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Live Project")
        self.assertNotContains(response, "Hidden Project")
        self.assertContains(response, "Live Article")

    def test_home_handles_empty_database(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "empty-state")


class StaticPageTests(SiteTestCase):
    def test_about_page(self):
        response = self.client.get(reverse("about"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portfolio/about.html")

    def test_contact_page_renders_form(self):
        response = self.client.get(reverse("contact"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="message"')

    def test_robots_txt(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response["Content-Type"])
        self.assertIn("Sitemap:", response.content.decode())

    def test_sitemap_is_bilingual(self):
        make_project(title="Sitemapped")
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("application/xml", response["Content-Type"])
        self.assertIn("<loc>http://testserver/</loc>", body)
        self.assertIn("hreflang=\"fa\"", body)
        self.assertIn("hreflang=\"en\"", body)
        self.assertIn("hreflang=\"x-default\"", body)
        self.assertIn("/sitemapped/", body)

    def test_sitemap_links_alternate_languages(self):
        make_project(title="Bilingual Project")
        body = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("<loc>http://testserver/fa/projects/</loc>", body)
        self.assertIn("<loc>http://testserver/projects/</loc>", body)

    def test_robots_does_not_disallow_a_nonexistent_path(self):
        body = self.client.get("/robots.txt").content.decode()
        self.assertNotIn("/django-admin/", body)
        self.assertIn("Disallow: /admin/", body)

    def test_custom_404_page(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")


class ProjectViewTests(SiteTestCase):
    def test_list_shows_published_projects(self):
        make_project(title="Visible Project")
        make_project(title="Draft Project", is_published=False)
        response = self.client.get(reverse("project_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Visible Project")
        self.assertNotContains(response, "Draft Project")

    def test_filter_by_category(self):
        from portfolio.models import ProjectCategory

        design = ProjectCategory.objects.create(name="Design")
        make_project(title="Design Work", category=design)
        make_project(title="Backend Work")
        response = self.client.get(reverse("project_list"), {"category": design.slug})
        self.assertContains(response, "Design Work")
        self.assertNotContains(response, "Backend Work")

    def test_unknown_category_returns_empty_list(self):
        make_project(title="Only Project")
        response = self.client.get(reverse("project_list"), {"category": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Only Project")

    def test_empty_search_explains_the_search_not_publishing(self):
        """A visitor who searched should not be told to publish a project."""
        make_project(title="Only Project")
        response = self.client.get(reverse("project_list"), {"q": "nothing-matches"})
        self.assertContains(response, "No projects match your search")
        self.assertNotContains(response, "Publish your first project")

    def test_search_matches_technology(self):
        project = make_project(title="Nameless")
        from portfolio.models import Technology

        project.technologies.add(Technology.objects.create(name="PostgreSQL"))
        response = self.client.get(reverse("project_list"), {"q": "postgres"})
        self.assertContains(response, "Nameless")

    def test_search_hides_the_featured_lead(self):
        """A featured project must not appear above results it does not match."""
        make_project(title="Unrelated Featured", featured=True)
        make_project(title="Matching Project")
        response = self.client.get(reverse("project_list"), {"q": "matching"})
        self.assertContains(response, "Matching Project")
        self.assertNotContains(response, "Unrelated Featured")
        self.assertIsNone(response.context["featured_project"])

    def test_featured_project_is_not_repeated_in_the_grid(self):
        featured = make_project(title="Featured Project", featured=True)
        make_project(title="Second Project")
        response = self.client.get(reverse("project_list"))
        self.assertEqual(response.context["featured_project"], featured)
        self.assertEqual(
            response.content.decode().count(
                f'href="{featured.get_absolute_url()}"'
            ),
            1,
        )

    def test_pagination_uses_persian_digits(self):
        for index in range(9):
            make_project(title=f"Persian page {index}")
        response = self.client.get("/fa/projects/")
        self.assertContains(response, "۲")
        self.assertContains(response, 'href="?page=2"')

    def test_project_card_label_separates_title_and_action(self):
        make_project(title="Label Project")
        body = self.client.get(reverse("project_list")).content.decode()
        self.assertIn('aria-label="Label Project — View project"', body)

    def test_detail_page(self):
        project = make_project(title="Detail Page Project")
        response = self.client.get(project.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portfolio/project_detail.html")
        self.assertContains(response, "Detail Page Project")

    def test_unicode_slug_detail_page_resolves(self):
        project = make_project(title="سلام دنیا")
        self.assertEqual(self.client.get(project.get_absolute_url()).status_code, 200)
        response = self.client.get(f"/fa/projects/{project.slug}/")
        self.assertEqual(response.status_code, 200)

    def test_detail_hidden_for_drafts(self):
        project = make_project(title="Secret", is_published=False)
        response = self.client.get(f"/projects/{project.slug}/")
        self.assertEqual(response.status_code, 404)

    def test_detail_hidden_for_future_publication(self):
        project = make_project(
            title="Later", published_at=timezone.now() + timedelta(days=5)
        )
        response = self.client.get(f"/projects/{project.slug}/")
        self.assertEqual(response.status_code, 404)

    def test_pagination(self):
        for index in range(8):
            make_project(title=f"Project number {index}")
        response = self.client.get(reverse("project_list"))
        self.assertTrue(response.context["page_obj"].has_next)
        response = self.client.get(reverse("project_list"), {"page": 2})
        self.assertEqual(response.status_code, 200)


class BlogViewTests(SiteTestCase):
    def test_list_shows_published_articles(self):
        make_article(title="Published Article")
        make_article(title="Draft Article", is_published=False)
        response = self.client.get(reverse("blog_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Published Article")
        self.assertNotContains(response, "Draft Article")

    def test_search_filters_articles(self):
        make_article(title="Django tips", excerpt="About Django")
        make_article(title="Cooking notes", excerpt="About food")
        response = self.client.get(reverse("blog_list"), {"q": "django"})
        self.assertContains(response, "Django tips")
        self.assertNotContains(response, "Cooking notes")

    def test_filter_by_tag(self):
        tagged = make_article(title="Tagged Article")
        tagged.tags.add(Tag.objects.create(name="Python"))
        make_article(title="Untagged Article")
        response = self.client.get(reverse("blog_list"), {"tag": "python"})
        self.assertContains(response, "Tagged Article")
        self.assertNotContains(response, "Untagged Article")

    def test_filter_by_category(self):
        category = ArticleCategory.objects.create(name="Engineering")
        make_article(title="Engineering Post", category=category)
        make_article(title="Other Post")
        response = self.client.get(reverse("blog_list"), {"category": category.slug})
        self.assertContains(response, "Engineering Post")
        self.assertNotContains(response, "Other Post")

    def test_article_detail(self):
        article = make_article(title="Readable Article")
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "portfolio/article_detail.html")

    def test_article_without_tags_hides_the_tag_block(self):
        article = make_article(title="No Tags Here")
        response = self.client.get(article.get_absolute_url())
        self.assertNotContains(response, "article-tags")

    def test_article_detail_hidden_for_drafts(self):
        article = make_article(title="Unfinished", is_published=False)
        response = self.client.get(f"/journal/{article.slug}/")
        self.assertEqual(response.status_code, 404)

    def test_related_articles_ignore_self(self):
        category = ArticleCategory.objects.create(name="Shared Topic")
        article = make_article(title="Main Article", category=category)
        same = make_article(title="Same Category", category=category)
        response = self.client.get(article.get_absolute_url())
        related = list(response.context["related_articles"])
        self.assertIn(same, related)
        self.assertNotIn(article, related)


class ContactViewTests(SiteTestCase):
    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_valid_submission_is_stored(self):
        response = self.client.post(reverse("contact"), contact_payload())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(ContactMessage.objects.get().email, "visitor@example.com")

    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_invalid_submission_shows_errors(self):
        response = self.client.post(
            reverse("contact"), contact_payload(email="not-an-email")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertTrue(response.context["form"].errors)

    @override_settings(CONTACT_MIN_FILL_SECONDS=0)
    def test_honeypot_discards_submission(self):
        response = self.client.post(
            reverse("contact"), contact_payload(website="http://spam.example")
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_too_fast_submission_is_rejected(self):
        import time

        from django.core import signing

        from portfolio.forms import CONTACT_TIMESTAMP_SALT

        payload = contact_payload(
            timestamp=signing.dumps(time.time(), salt=CONTACT_TIMESTAMP_SALT)
        )
        response = self.client.post(reverse("contact"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_unsigned_timestamp_is_rejected(self):
        response = self.client.post(
            reverse("contact"), contact_payload(timestamp="forged")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)

    @override_settings(CONTACT_MIN_FILL_SECONDS=0, CONTACT_RATE_LIMIT=2)
    def test_rate_limit(self):
        for _ in range(2):
            self.client.post(reverse("contact"), contact_payload())
        response = self.client.post(reverse("contact"), contact_payload())
        self.assertEqual(response.status_code, 429)
        self.assertEqual(ContactMessage.objects.count(), 2)

    @override_settings(CONTACT_MIN_FILL_SECONDS=0, CONTACT_RATE_LIMIT=1)
    def test_rate_limited_response_keeps_the_visitors_input(self):
        self.client.post(reverse("contact"), contact_payload())
        response = self.client.post(
            reverse("contact"),
            contact_payload(name="Kept Name", message="A message that must survive."),
        )
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Kept Name", status_code=429)
        self.assertContains(
            response, "A message that must survive.", status_code=429
        )

    def test_non_field_errors_are_rendered(self):
        from portfolio.forms import ContactForm

        class RejectingForm(ContactForm):
            def clean(self):
                raise forms.ValidationError("Form level problem.")

        form = RejectingForm(data=contact_payload())
        form.is_valid()
        html = render_to_string("portfolio/contact.html", {"form": form})
        self.assertIn("Form level problem.", html)
        self.assertIn("Please fix the highlighted fields.", html)
