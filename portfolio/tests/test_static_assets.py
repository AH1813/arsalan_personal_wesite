"""Production static files: hashed names, the manifest and cache headers.

In production WhiteNoise serves ``STATIC_ROOT`` and every asset is collected by
``ManifestStaticFilesStorage``, which renames it to ``name.<12 hex>.ext`` and
records the mapping in ``staticfiles.json``.  ``{% static %}`` resolves through
that manifest, so a template never hard-codes a hash and a new release gets new
URLs.

Development and the test-suite use the plain storage instead (no manifest has
to exist on a fresh clone), therefore the tests below collect the real assets
into a temporary ``STATIC_ROOT`` before exercising the production storage.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.core.management import call_command
from django.template import Context, Template
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from config.settings import staticfiles_backend

from .factories import make_project

MANIFEST_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"
PLAIN_STORAGE = "django.contrib.staticfiles.storage.StaticFilesStorage"
# ``ManifestStaticFilesStorage`` appends ``.<12 hex chars>`` before the
# extension, or at the very end for files without one (e.g. admin/img/LICENSE).
HASHED_NAME = re.compile(r"\.[0-9a-f]{12}(?:\.|$)")
# WhiteNoise's ``FOREVER``: ten years, only for content-hashed names.
IMMUTABLE = "max-age=315360000, public, immutable"

# Assets referenced from the public templates.
TEMPLATE_ASSETS = (
    "css/site.css",
    "js/site.js",
    "js/theme-init.js",
    "img/favicon.svg",
)
# site.css loads no bitmaps of its own: every image comes from a template tag,
# so there is no unhashed relative url() for collectstatic to rewrite.
CSS_ASSETS: tuple[str, ...] = ()


def collect_static_into_temp_dir(testcase):
    """Collect the real assets into a throwaway STATIC_ROOT (manifest mode)."""
    static_root = tempfile.mkdtemp(prefix="staticfiles-")
    testcase.addClassCleanup(shutil.rmtree, static_root, True)
    overrides = override_settings(
        STATIC_ROOT=static_root,
        STORAGES={
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {"BACKEND": MANIFEST_STORAGE},
        },
    )
    overrides.enable()
    testcase.addClassCleanup(overrides.disable)
    call_command("collectstatic", interactive=False, verbosity=0, clear=True)
    manifest = json.loads(
        (Path(static_root) / "staticfiles.json").read_text(encoding="utf-8")
    )
    return static_root, manifest["paths"]


class StaticStorageConfigurationTests(SimpleTestCase):
    def test_production_selects_the_manifest_storage(self):
        self.assertEqual(staticfiles_backend(debug=False, testing=False), MANIFEST_STORAGE)

    def test_development_selects_the_plain_storage(self):
        self.assertEqual(staticfiles_backend(debug=True, testing=False), PLAIN_STORAGE)

    def test_test_suite_selects_the_plain_storage(self):
        self.assertEqual(staticfiles_backend(debug=False, testing=True), PLAIN_STORAGE)

    def test_configured_backend_matches_the_current_mode(self):
        expected = staticfiles_backend(settings.DEBUG, settings.TESTING)
        self.assertEqual(settings.STORAGES["staticfiles"]["BACKEND"], expected)
        self.assertEqual(settings.STORAGES["staticfiles"]["BACKEND"], PLAIN_STORAGE)

    def test_missing_manifest_entries_are_fatal(self):
        self.assertTrue(settings.WHITENOISE_MANIFEST_STRICT)

    def test_unversioned_assets_are_not_cached_for_a_year(self):
        self.assertLessEqual(settings.WHITENOISE_MAX_AGE, 60)

    def test_templates_use_the_static_tag(self):
        offenders = []
        templates = Path(settings.BASE_DIR) / "templates"
        for path in sorted(templates.rglob("*.html")):
            for number, line in enumerate(
                path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                if re.search(r"""["']/static/""", line):
                    location = path.relative_to(settings.BASE_DIR)
                    offenders.append(f"{location}:{number}")
        self.assertEqual(offenders, [], "Hard-coded static URLs in templates")

    def test_development_renders_unhashed_urls(self):
        rendered = Template("{% load static %}{% static 'css/site.css' %}").render(
            Context()
        )
        self.assertEqual(rendered, settings.STATIC_URL + "css/site.css")
        self.assertIsNone(HASHED_NAME.search(rendered))

    def test_template_assets_exist_in_the_source_tree(self):
        for name in TEMPLATE_ASSETS + CSS_ASSETS:
            with self.subTest(asset=name):
                self.assertIsNotNone(
                    finders.find(name), f"{name} is not in a static files directory"
                )


class HashedStaticFilesTests(SimpleTestCase):
    """``collectstatic`` in production mode: hashed names and a manifest."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.static_root, cls.paths = collect_static_into_temp_dir(cls)

    def test_manifest_is_written_and_versioned(self):
        manifest = json.loads(
            (Path(self.static_root) / "staticfiles.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["version"], "1.1")
        self.assertTrue(manifest["hash"])
        self.assertTrue(manifest["paths"])

    def test_every_collected_asset_gets_a_content_hash(self):
        self.assertIn("css/site.css", self.paths)
        self.assertIn("js/site.js", self.paths)
        self.assertIn("admin/css/base.css", self.paths)
        for name, hashed in self.paths.items():
            with self.subTest(asset=name):
                self.assertRegex(hashed, HASHED_NAME.pattern)

    def test_hashed_files_exist_on_disk(self):
        for name in TEMPLATE_ASSETS + CSS_ASSETS:
            with self.subTest(asset=name):
                self.assertTrue((Path(self.static_root) / self.paths[name]).is_file())

    def test_static_tag_resolves_through_the_manifest(self):
        rendered = Template("{% load static %}{% static 'css/site.css' %}").render(
            Context()
        )
        self.assertEqual(rendered, settings.STATIC_URL + self.paths["css/site.css"])
        self.assertRegex(rendered, HASHED_NAME.pattern)

    def test_css_has_no_relative_asset_urls(self):
        """A relative url() in the stylesheet would ship an unhashed image path
        and survive cache busting; images belong in template tags."""
        css = (Path(self.static_root) / self.paths["css/site.css"]).read_text(
            encoding="utf-8"
        )
        self.assertEqual(re.findall(r'url\("\.\./[^"]+"\)', css), [])

    def test_compressed_variants_are_collected(self):
        hashed_css = Path(self.static_root) / self.paths["css/site.css"]
        self.assertTrue(Path(f"{hashed_css}.gz").is_file())

    def test_unhashed_copies_are_kept_for_cached_html(self):
        # A visitor with an older HTML page still requests the unhashed URL.
        self.assertTrue((Path(self.static_root) / "css/site.css").is_file())

    def test_a_name_missing_from_the_manifest_fails_loudly(self):
        with self.assertRaisesMessage(
            ValueError, "Missing staticfiles manifest entry for 'css/missing.css'"
        ):
            staticfiles_storage.url("css/missing.css")


class HashedStaticFilesServingTests(TestCase):
    """WhiteNoise serves the collected files with the right cache headers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.static_root, cls.paths = collect_static_into_temp_dir(cls)

    def static_url(self, name: str) -> str:
        return settings.STATIC_URL + self.paths[name]

    def test_pages_link_hashed_assets(self):
        make_project()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.static_url("css/site.css"))
        self.assertContains(response, self.static_url("js/site.js"))
        self.assertContains(response, self.static_url("img/favicon.svg"))

    def test_persian_pages_link_hashed_assets(self):
        make_project()
        response = self.client.get("/fa/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.static_url("css/site.css"))

    def test_hashed_css_is_immutable(self):
        response = self.client.get(self.static_url("css/site.css"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/css"))
        self.assertEqual(response["Cache-Control"], IMMUTABLE)

    def test_hashed_javascript_and_images_are_immutable(self):
        for name in ("js/site.js", "img/favicon.svg", "img/hero-scene.webp"):
            with self.subTest(asset=name):
                response = self.client.get(self.static_url(name))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["Cache-Control"], IMMUTABLE)

    def test_unhashed_assets_are_not_immutable(self):
        response = self.client.get(settings.STATIC_URL + "css/site.css")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Cache-Control"],
            f"max-age={settings.WHITENOISE_MAX_AGE}, public",
        )
        self.assertNotIn("immutable", response["Cache-Control"])

    def test_html_is_never_cached_as_immutable(self):
        make_project()
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("immutable", response.headers.get("Cache-Control", ""))

    def test_hashed_css_is_served_compressed(self):
        response = self.client.get(
            self.static_url("css/site.css"), headers={"accept-encoding": "gzip"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Encoding"], "gzip")
