"""Project cards must be valid HTML: no nested anchors, real link targets."""

from __future__ import annotations

from html.parser import HTMLParser

from django.template.loader import render_to_string
from django.urls import reverse

from .factories import SiteTestCase, make_project


class AnchorAudit(HTMLParser):
    """Collect anchors and count anchors that start inside another anchor."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.open_anchors = 0
        self.nested = 0
        self.links: list[dict[str, str]] = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        if self.open_anchors:
            self.nested += 1
        self.open_anchors += 1
        self.links.append({key: value or "" for key, value in attrs})

    def handle_endtag(self, tag):
        if tag == "a" and self.open_anchors:
            self.open_anchors -= 1


def audit(html: str) -> AnchorAudit:
    parser = AnchorAudit()
    parser.feed(html)
    parser.close()
    return parser


class ProjectCardMarkupTests(SiteTestCase):
    def test_card_without_external_links_is_one_anchor(self):
        project = make_project(title="Quiet Project")
        html = render_to_string(
            "partials/project_card.html", {"project": project, "index": 1}
        )
        result = audit(html)
        self.assertEqual(result.nested, 0)
        self.assertEqual(len(result.links), 1)
        self.assertEqual(result.links[0]["href"], project.get_absolute_url())
        self.assertIn("Quiet Project", result.links[0]["aria-label"])
        self.assertIn("View project", result.links[0]["aria-label"])

    def test_card_with_live_and_source_links_has_no_nested_anchors(self):
        project = make_project(
            title="Linked Project",
            live_url="https://example.com/live",
            source_url="https://example.com/source",
        )
        html = render_to_string(
            "partials/project_card.html", {"project": project, "index": 1}
        )
        result = audit(html)
        self.assertEqual(result.nested, 0)
        self.assertEqual(len(result.links), 3)

        by_href = {link["href"]: link for link in result.links}
        self.assertEqual(
            set(by_href),
            {
                project.get_absolute_url(),
                "https://example.com/live",
                "https://example.com/source",
            },
        )
        detail = by_href[project.get_absolute_url()]
        self.assertNotIn("target", detail)
        for href in ("https://example.com/live", "https://example.com/source"):
            link = by_href[href]
            self.assertEqual(link["target"], "_blank")
            self.assertEqual(link["rel"], "noopener noreferrer")
            self.assertIn("Linked Project", link["aria-label"])

    def test_card_with_only_a_live_demo(self):
        project = make_project(title="Demo Project", live_url="https://example.com/demo")
        html = render_to_string(
            "partials/project_card.html", {"project": project, "index": 1}
        )
        result = audit(html)
        self.assertEqual(result.nested, 0)
        self.assertEqual(len(result.links), 2)

    def test_project_list_page_has_no_nested_anchors(self):
        make_project(title="Plain Project")
        make_project(
            title="Both Links",
            live_url="https://example.com/live",
            source_url="https://example.com/source",
            featured=True,
        )
        body = self.client.get(reverse("project_list")).content.decode()
        self.assertEqual(audit(body).nested, 0)

    def test_project_detail_page_has_no_nested_anchors(self):
        project = make_project(
            title="Detail Links",
            live_url="https://example.com/live",
            source_url="https://example.com/source",
        )
        body = self.client.get(project.get_absolute_url()).content.decode()
        self.assertEqual(audit(body).nested, 0)

    def test_card_detail_link_resolves(self):
        project = make_project(title="Reachable Project")
        html = render_to_string(
            "partials/project_card.html", {"project": project, "index": 1}
        )
        href = audit(html).links[0]["href"]
        self.assertEqual(self.client.get(href).status_code, 200)
