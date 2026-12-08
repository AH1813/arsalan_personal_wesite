"""Tests for the ``check_static_manifest`` deployment command.

The command validates an already collected ``STATIC_ROOT``.  The fixtures below
build small but realistic manifests (unhashed source copies plus content-hashed
files, exactly like ``collectstatic`` writes them) so every failure mode can be
exercised without touching the repository's ``staticfiles/`` directory.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import posixpath
import shutil
import tempfile
from pathlib import Path

from django.core.management import call_command, execute_from_command_line
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from .test_static_assets import collect_static_into_temp_dir

MANIFEST_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"
REQUIRED_ASSETS = (
    "css/site.css",
    "js/site.js",
    "js/theme-init.js",
    "img/favicon.svg",
)


class ManifestFixture:
    """A throwaway STATIC_ROOT with collected assets and a manifest."""

    def __init__(self, testcase):
        self.root = Path(tempfile.mkdtemp(prefix="manifest-check-"))
        testcase.addCleanup(shutil.rmtree, self.root, True)
        self.entries: dict[str, str] = {}

    def add(self, name: str, content) -> str:
        """Write the unhashed and hashed copies of one asset; return the hash."""
        data = content.encode("utf-8") if isinstance(content, str) else content
        digest = hashlib.md5(data, usedforsecurity=False).hexdigest()[:12]
        directory, base = posixpath.split(name)
        stem, extension = posixpath.splitext(base)
        collected = posixpath.join(directory, f"{stem}.{digest}{extension}")
        for relative in (name, collected):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.entries[name] = collected
        return collected

    def write_manifest(self, entries: dict[str, str] | None = None, **overrides):
        document = {
            "version": "1.1",
            "hash": "0123456789ab",
            "paths": dict(self.entries if entries is None else entries),
        }
        document.update(overrides)
        (self.root / "staticfiles.json").write_text(
            json.dumps(document), encoding="utf-8"
        )
        return document


def build_fixture(testcase, css_extra: str = "") -> ManifestFixture:
    """A valid release: CSS with a hashed image and font, plus required assets."""
    fixture = ManifestFixture(testcase)
    hero = fixture.add("img/hero.webp", b"webp-image-bytes")
    font = fixture.add("fonts/site.woff2", b"font-bytes")
    css = (
        'body { background: url("../%s"); }\n'
        '@font-face { font-family: Site; src: url("../%s") format("woff2"); }\n'
        % (hero, font)
    ) + css_extra
    fixture.add("css/site.css", css)
    fixture.add("js/site.js", "console.log('site');")
    fixture.add("js/theme-init.js", "/* pre-paint theme */")
    fixture.add("img/favicon.svg", "<svg xmlns='http://www.w3.org/2000/svg'></svg>")
    fixture.add("img/photo.webp", b"photo-bytes")
    fixture.write_manifest()
    return fixture


class StaticManifestCommandTests(SimpleTestCase):
    def setUp(self):
        self.fixture = build_fixture(self)

    def run_command(self, root: Path | None = None, **options):
        out, err = io.StringIO(), io.StringIO()
        call_command(
            "check_static_manifest",
            static_root=str(root or self.fixture.root),
            stdout=out,
            stderr=err,
            **options,
        )
        return out.getvalue(), err.getvalue()

    def expect_failure(self, *fragments: str, root: Path | None = None):
        out, err = io.StringIO(), io.StringIO()
        with self.assertRaises(CommandError) as caught:
            call_command(
                "check_static_manifest",
                static_root=str(root or self.fixture.root),
                stdout=out,
                stderr=err,
            )
        message = str(caught.exception)
        for fragment in fragments:
            self.assertIn(fragment, message)
        return message, err.getvalue()

    # -- success -------------------------------------------------------------
    def test_valid_manifest_passes(self):
        out, err = self.run_command()
        self.assertIn("Manifest version 1.1", out)
        self.assertIn("Verified 7 content-hashed files", out)
        self.assertIn("2 local CSS reference(s) in 1 stylesheet(s)", out)
        self.assertIn(", ".join(REQUIRED_ASSETS), out)
        self.assertIn("Static manifest OK", out)
        self.assertEqual(err, "")

    def test_external_and_embedded_css_urls_are_ignored(self):
        fixture = build_fixture(
            self,
            css_extra=(
                '\n@import "https://fonts.example/css";\n'
                ".a { background: url(data:image/svg+xml;base64,AAAA); }\n"
                '.b { background: url("#paint"); }\n'
                ".c { background: url(//cdn.example/x.png); }\n"
            ),
        )
        out, _err = self.run_command(root=fixture.root)
        self.assertIn("Static manifest OK", out)

    # -- missing or broken manifest -----------------------------------------
    def test_missing_manifest_fails(self):
        (self.fixture.root / "staticfiles.json").unlink()
        self.expect_failure("is missing", "collectstatic")

    def test_invalid_json_fails(self):
        (self.fixture.root / "staticfiles.json").write_text("{", encoding="utf-8")
        self.expect_failure("is not valid JSON")

    def test_unsupported_manifest_version_fails(self):
        self.fixture.write_manifest(version="1.0")
        self.expect_failure("Unsupported manifest version")

    def test_invalid_paths_hash_fails(self):
        self.fixture.write_manifest(hash="not-a-hash")
        self.expect_failure("paths hash", "not a hex digest")

    def test_paths_must_be_a_non_empty_object(self):
        for paths in ([], {}):
            with self.subTest(paths=paths):
                self.fixture.write_manifest(paths=paths)
                self.expect_failure('"paths" must be a non-empty object')

    def test_manifest_root_must_be_an_object(self):
        (self.fixture.root / "staticfiles.json").write_text("[]", encoding="utf-8")
        self.expect_failure("must be a JSON object")

    def test_missing_static_root_fails(self):
        root = self.fixture.root / "not-collected"
        with self.assertRaisesMessage(CommandError, "does not exist"):
            self.run_command(root=root)

    # -- entries, hashes and files ------------------------------------------
    def test_missing_collected_file_fails(self):
        (self.fixture.root / self.fixture.entries["img/photo.webp"]).unlink()
        self.expect_failure("does not exist in STATIC_ROOT")

    def test_hashed_name_must_match_the_source_asset(self):
        entries = dict(self.fixture.entries)
        site_css = entries["css/site.css"]
        entries["css/site.css"] = "css/other" + site_css[len("css/site") :]
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("not the content-hashed name derived from 'css/site.css'")

    def test_hash_must_match_the_collected_bytes(self):
        collected = self.fixture.root / self.fixture.entries["js/site.js"]
        collected.write_bytes(b"tampered after collection")
        self.expect_failure("hashes to", "Re-run collectstatic")

    def test_unhashed_collected_name_is_rejected(self):
        entries = dict(self.fixture.entries)
        entries["js/site.js"] = "js/site.js"
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("not the content-hashed name")

    # -- unsafe paths --------------------------------------------------------
    def test_path_traversal_in_a_manifest_name_is_rejected(self):
        entries = dict(self.fixture.entries)
        entries["../escape.css"] = self.fixture.entries["css/site.css"]
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("traversal")

    def test_absolute_collected_path_is_rejected(self):
        entries = dict(self.fixture.entries)
        entries["img/favicon.svg"] = "/etc/passwd"
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("absolute")

    def test_symlink_out_of_static_root_is_rejected(self):
        outside = Path(tempfile.mkdtemp(prefix="manifest-outside-"))
        self.addCleanup(shutil.rmtree, outside, True)
        target = outside / "secret.txt"
        target.write_text("not a static asset", encoding="utf-8")
        link = self.fixture.root / "img/link.0123456789ab.svg"
        try:
            os.symlink(target, link)
        except (OSError, NotImplementedError) as exc:
            # Windows only allows symlinks with Developer Mode enabled or the
            # SeCreateSymbolicLinkPrivilege (e.g. an elevated shell); elsewhere
            # the filesystem may not support them at all.  The rejection itself
            # is still covered wherever links can be created.
            self.skipTest(
                "cannot create a symbolic link on this system, so the escape "
                f"it exercises cannot be simulated: {exc}"
            )
        entries = dict(self.fixture.entries)
        entries["img/link.svg"] = "img/link.0123456789ab.svg"
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("resolves outside STATIC_ROOT")

    def test_manifest_outside_static_root_is_refused(self):
        outside = Path(tempfile.mkdtemp(prefix="manifest-other-"))
        self.addCleanup(shutil.rmtree, outside, True)
        manifest = outside / "staticfiles.json"
        manifest.write_text(
            (self.fixture.root / "staticfiles.json").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        with self.assertRaisesMessage(
            CommandError, "must live inside STATIC_ROOT"
        ):
            call_command(
                "check_static_manifest",
                static_root=str(self.fixture.root),
                manifest=str(manifest),
            )

    # -- stylesheets ---------------------------------------------------------
    def test_css_reference_to_a_missing_file_fails(self):
        css_extra = '\n.extra { background: url("../img/gone.0123456789ab.webp"); }\n'
        fixture = build_fixture(self, css_extra=css_extra)
        self.expect_failure("does not exist", root=fixture.root)

    def test_css_reference_that_was_not_rewritten_fails(self):
        fixture = build_fixture(
            self, css_extra='\n.extra { background: url("../img/photo.webp"); }\n'
        )
        self.expect_failure("did not rewrite", root=fixture.root)

    # -- critical assets -----------------------------------------------------
    def test_missing_critical_asset_fails(self):
        entries = dict(self.fixture.entries)
        del entries["css/site.css"]
        self.fixture.write_manifest(entries=entries)
        self.expect_failure("Required asset 'css/site.css' is missing")

    def test_every_required_asset_is_checked(self):
        entries = dict(self.fixture.entries)
        for name in REQUIRED_ASSETS:
            del entries[name]
        self.fixture.write_manifest(entries=entries)
        _message, err = self.expect_failure("Required asset")
        for name in REQUIRED_ASSETS:
            self.assertIn(name, err)

    # -- options -------------------------------------------------------------
    def test_collect_runs_collectstatic_then_validates(self):
        root = Path(tempfile.mkdtemp(prefix="manifest-collect-"))
        self.addCleanup(shutil.rmtree, root, True)
        with override_settings(
            STORAGES={
                "default": {
                    "BACKEND": "django.core.files.storage.FileSystemStorage"
                },
                "staticfiles": {"BACKEND": MANIFEST_STORAGE},
            }
        ):
            out, err = self.run_command(root=root, collect=True)
        self.assertTrue((root / "staticfiles.json").is_file())
        self.assertIn("Collecting static files", out)
        self.assertIn("Static manifest OK", out)
        self.assertEqual(err, "")

    def test_collect_requires_the_manifest_storage(self):
        with self.assertRaisesMessage(CommandError, "would not write a manifest"):
            self.run_command(collect=True)

    def test_failure_uses_a_non_zero_exit_code(self):
        (self.fixture.root / "staticfiles.json").unlink()
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as caught:
                execute_from_command_line(
                    [
                        "manage.py",
                        "check_static_manifest",
                        "--static-root",
                        str(self.fixture.root),
                    ]
                )
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("Static manifest check failed", stderr.getvalue())


class CollectedStaticManifestTests(SimpleTestCase):
    """The real collected assets must satisfy the deployment check."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.static_root, cls.paths = collect_static_into_temp_dir(cls)

    def test_real_collected_release_passes(self):
        out, err = io.StringIO(), io.StringIO()
        call_command(
            "check_static_manifest",
            static_root=self.static_root,
            stdout=out,
            stderr=err,
        )
        report = out.getvalue()
        self.assertIn("Static manifest OK", report)
        self.assertIn(f"{len(self.paths)} entries", report)
        self.assertEqual(err.getvalue(), "")

    def test_default_static_root_is_used(self):
        # ``collect_static_into_temp_dir`` points settings.STATIC_ROOT at the
        # temporary collection, which is what the command reads by default.
        out, err = io.StringIO(), io.StringIO()
        call_command("check_static_manifest", stdout=out, stderr=err)
        self.assertIn("Static manifest OK", out.getvalue())
