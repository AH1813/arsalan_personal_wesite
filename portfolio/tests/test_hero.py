"""Homepage hero behaviour.

These tests describe what a visitor actually gets: the artwork as a decorative
image, every hero word as editable markup, working navigation and language
switching, and social links that come only from the configured data. They
avoid pinning exact whitespace or class lists that change whenever the design
is tuned.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from PIL import Image

from ..models import SiteSettings, SocialLink
from ..templatetags.portfolio_tags import hero_artwork, hero_scene

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class PageParser(HTMLParser):
    """Collect the rendered page into a small queryable tree."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.roots: list[dict] = []
        self._stack: list[dict] = []

    def handle_starttag(self, tag, attrs):
        node = {"tag": tag, "attrs": dict(attrs), "text": "", "children": []}
        (self._stack[-1]["children"] if self._stack else self.roots).append(node)
        if tag not in VOID_TAGS:
            self._stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index]["tag"] == tag:
                del self._stack[index:]
                break

    def handle_data(self, data):
        if self._stack and data.strip():
            self._stack[-1]["text"] += data

    def find_all(self, tag=None, cls=None, **attrs) -> list[dict]:
        wanted = [(key.replace("_", "-"), value) for key, value in attrs.items()]
        found: list[dict] = []

        def walk(node):
            classes = (node["attrs"].get("class") or "").split()
            if (
                (tag is None or node["tag"] == tag)
                and (cls is None or cls in classes)
                and all(node["attrs"].get(key) == value for key, value in wanted)
            ):
                found.append(node)
            for child in node["children"]:
                walk(child)

        for root in self.roots:
            walk(root)
        return found

    def text_of(self, tag=None, cls=None, **attrs) -> str:
        nodes = self.find_all(tag=tag, cls=cls, **attrs)
        return " ".join(" ".join(node["text"].split()) for node in nodes).strip()


def parse(html: str) -> PageParser:
    parser = PageParser()
    parser.feed(html)
    parser.close()
    return parser


class HeroArtworkAssetTests(SimpleTestCase):
    def test_both_portrait_formats_are_present_and_addressed(self):
        """The tag only advertises files that really exist in static storage."""
        artwork = hero_artwork()
        self.assertTrue(finders.find("img/hero-portrait.webp"))
        self.assertTrue(finders.find("img/hero-portrait.png"))
        self.assertTrue(artwork["webp"].endswith("hero-portrait.webp"))
        self.assertTrue(artwork["png"].endswith("hero-portrait.png"))

    def test_portrait_is_a_transparent_cut_out(self):
        """A cut-out, not a rectangular plate: the portrait must sit on either
        theme with no card edge, so its corners are fully transparent."""
        path = finders.find("img/hero-portrait.png")
        with Image.open(path) as image:
            self.assertEqual(image.mode, "RGBA")
            alpha = image.getchannel("A")
            for corner in ((0, 0), (image.width - 1, 0), (0, image.height - 1)):
                self.assertEqual(alpha.getpixel(corner), 0, f"opaque corner at {corner}")


class HeroSceneAssetTests(SimpleTestCase):
    """The homepage plate is the owner's supplied artwork file."""

    def test_both_scene_formats_are_present_and_addressed(self):
        scene = hero_scene()
        self.assertTrue(finders.find("img/hero-scene.webp"))
        self.assertTrue(finders.find("img/hero-scene.jpg"))
        self.assertTrue(scene["webp"].endswith("hero-scene.webp"))
        self.assertTrue(scene["jpg"].endswith("hero-scene.jpg"))

    def test_scene_is_a_wide_opaque_plate(self):
        """Full-bleed background artwork, not a cut-out card: the file is an
        opaque 16:9 scene, so it can reach the section edges at every width."""
        with Image.open(finders.find("img/hero-scene.jpg")) as image:
            self.assertEqual(image.mode, "RGB")
            self.assertAlmostEqual(image.width / image.height, 16 / 9, places=2)


class HeroTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.load()
        self.site.brand_name = "ARSALAN"
        self.site.job_title = "Software Developer"
        self.site.job_title_fa = "توسعه‌دهنده نرم‌افزار"
        self.site.hero_title = "Turning Ideas Into Reality"
        self.site.hero_title_fa = "ایده‌ها را به واقعیت تبدیل می‌کنم"
        self.site.hero_title_accent = ""
        self.site.hero_title_accent_fa = ""
        self.site.save()

    def home(self) -> PageParser:
        return parse(self.client.get("/").content.decode())

    def test_every_hero_word_is_markup(self):
        page = self.home()
        self.assertEqual(page.text_of("h1", "hero-name"), "ARSALAN")
        self.assertEqual(page.text_of("p", "hero-role"), "Software Developer")
        self.assertIn("Turning Ideas Into Reality", page.text_of("p", "hero-tagline"))
        self.assertIn("I build digital experiences", page.text_of("p", "hero-lead"))

    def test_artwork_is_decorative_and_never_carries_copy(self):
        page = self.home()
        plates = page.find_all("img", "hero-artwork")
        self.assertEqual(len(plates), 1)
        self.assertEqual(plates[0]["attrs"].get("alt"), "")
        self.assertEqual(plates[0]["attrs"].get("width"), "1280")
        self.assertEqual(plates[0]["attrs"].get("height"), "720")
        stages = page.find_all(cls="hero-stage")
        self.assertEqual(len(stages), 1)
        self.assertEqual(stages[0]["attrs"].get("aria-hidden"), "true")
        self.assertEqual(stages[0]["text"].strip(), "")
        self.assertEqual(len(page.find_all("h1")), 1)

    def test_plate_precedes_the_copy_for_the_stacked_layout(self):
        """Phones place the plate after the copy through CSS order, so the
        plate has to be a sibling of the copy, not nested inside it."""
        page = self.home()
        stages = page.find_all(cls="hero-stage")
        copies = page.find_all(cls="hero-copy")
        self.assertEqual(len(stages), 1)
        self.assertEqual(len(copies), 1)
        self.assertNotIn(copies[0], stages[0]["children"])

    def test_webp_is_preferred_and_preloaded(self):
        page = self.home()
        sources = page.find_all("source")
        self.assertTrue(
            any(s["attrs"].get("type") == "image/webp" for s in sources),
            "the picture element should offer a WebP source",
        )
        preloads = [
            link
            for link in page.find_all("link")
            if link["attrs"].get("rel") == "preload"
            and link["attrs"].get("as") == "image"
        ]
        self.assertEqual(len(preloads), 1)
        self.assertEqual(preloads[0]["attrs"].get("type"), "image/webp")
        self.assertTrue(preloads[0]["attrs"]["href"].endswith("hero-scene.webp"))
        self.assertEqual(preloads[0]["attrs"].get("fetchpriority"), "high")

    def test_hero_actions_point_at_real_pages(self):
        page = self.home()
        actions = page.find_all(cls="hero-actions")
        self.assertEqual(len(actions), 1)
        hrefs = [a["attrs"].get("href") for a in actions[0]["children"]]
        self.assertEqual(hrefs, ["/projects/", "/contact/"])

    def test_social_row_is_absent_when_nothing_is_configured(self):
        """No configured links means no icons at all, not four empty slots."""
        page = self.home()
        self.assertEqual(page.find_all(cls="hero-social"), [])

    def test_social_row_renders_only_configured_links_safely(self):
        SocialLink.objects.create(
            site=self.site, platform="github", url="https://github.com/example", order=1
        )
        SocialLink.objects.create(
            site=self.site, platform="email", url="mailto:hi@example.com", order=2
        )
        rows = self.home().find_all(cls="hero-social")
        self.assertEqual(len(rows), 1)
        links = rows[0]["children"][0]["children"] if rows[0]["children"] else []
        anchors = [node for li in rows[0]["children"] for node in li["children"]]
        hrefs = {a["attrs"].get("href") for a in anchors}
        self.assertEqual(hrefs, {"https://github.com/example", "mailto:hi@example.com"})
        external = next(a for a in anchors if a["attrs"]["href"].startswith("https://"))
        self.assertEqual(external["attrs"].get("target"), "_blank")
        rel = set((external["attrs"].get("rel") or "").split())
        self.assertTrue({"noopener", "noreferrer"} <= rel)
        self.assertTrue(external["attrs"].get("aria-label"))
        mail = next(a for a in anchors if a["attrs"]["href"].startswith("mailto:"))
        self.assertIsNone(mail["attrs"].get("target"))

    def test_header_is_a_single_nav_landmark_with_live_routes(self):
        page = self.home()
        navs = page.find_all("nav", id="primary-nav")
        self.assertEqual(len(navs), 1)
        self.assertTrue(navs[0]["attrs"].get("aria-label"))
        links = page.find_all("a", "nav-link")
        self.assertEqual(
            [link["attrs"]["href"] for link in links],
            ["/", "/about/", "/resume/", "/projects/", "/journal/", "/contact/"],
        )
        active = [link for link in links if link["attrs"].get("aria-current") == "page"]
        self.assertEqual([link["attrs"]["href"] for link in active], ["/"])
        self.assertEqual(len(page.find_all("button", "theme-toggle")), 1)
        self.assertEqual(len(page.find_all("button", "menu-toggle")), 1)

    def test_language_switch_leads_to_the_persian_home(self):
        switches = self.home().find_all("a", "lang-switch")
        self.assertEqual(len(switches), 1)
        self.assertEqual(switches[0]["attrs"]["href"], "/fa/")
        self.assertEqual(switches[0]["attrs"]["hreflang"], "fa")

    def test_persian_hero_is_rtl_and_translated(self):
        html = self.client.get("/fa/").content.decode()
        page = parse(html)
        self.assertEqual(page.find_all("html")[0]["attrs"].get("dir"), "rtl")
        self.assertEqual(page.text_of("p", "hero-role"), "توسعه‌دهنده نرم‌افزار")
        self.assertIn("ایده‌ها را به واقعیت تبدیل می‌کنم", page.text_of("p", "hero-tagline"))
        self.assertNotIn("Turning Ideas Into Reality", html)
        np = page.find_all("a", "nav-link")
        self.assertEqual(np[0]["attrs"]["href"], "/fa/")

    def test_footer_omits_the_social_column_until_links_exist(self):
        """An empty column used to print an admin instruction at visitors, so
        it is left out entirely until there is something to show."""
        page = self.home()
        footer = page.find_all("footer", "site-footer")[0]
        self.assertNotIn("has-social", (footer["attrs"].get("class") or "").split())
        self.assertEqual(page.find_all(cls="social-list"), [])
        self.assertEqual(page.find_all(cls="footer-empty"), [])

    def test_footer_lists_configured_links_in_both_languages(self):
        SocialLink.objects.create(
            site=self.site,
            platform="instagram",
            url="https://instagram.example/owner",
            order=1,
        )
        for url in ("/", "/fa/"):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn('class="site-footer has-social"', html)
                self.assertIn("https://instagram.example/owner", html)
                self.assertIn("<span>Instagram</span>", html)


class HeroLightVeilDirectionTests(SimpleTestCase):
    """The Persian plate is mirrored, so the light veil mirrors with it.

    One left-to-right veil covered the portrait and left the Persian copy on the
    raw charcoal plate, which made Persian + light read as a washed-out hero
    with dark type on dark artwork.
    """

    def setUp(self):
        super().setUp()
        self.css = Path(finders.find("css/site.css")).read_text(encoding="utf-8")

    def veil(self, selector: str) -> str:
        match = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", self.css)
        return match.group(1) if match else ""

    def test_persian_light_veil_starts_at_the_copy_side(self):
        body = self.veil('[dir="rtl"][data-theme="light"] .hero-stage::after')
        self.assertIn("270deg", body, "Persian light veil is missing or unmirrored")
        self.assertIn("var(--bg)", body)

    def test_english_light_veil_keeps_its_direction(self):
        body = self.veil('[data-theme="light"] .hero-stage::after')
        self.assertIn("90deg", body)
        self.assertIn("var(--bg)", body)
