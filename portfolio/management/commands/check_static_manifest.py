"""Validate the production static manifest before the app starts serving.

Production uses ``whitenoise.storage.CompressedManifestStaticFilesStorage``:
``collectstatic`` copies every asset under a content-hashed name and records the
mapping in ``staticfiles.json``.  Templates resolve ``{% static %}`` through
that manifest, so a stale, incomplete or unsafe manifest turns the first
request into a 500.  This command checks the collected release *before* traffic
arrives:

* the manifest exists, is valid JSON, and carries the expected version/hash;
* every entry maps to a content-hashed file inside ``STATIC_ROOT`` whose bytes
  still hash to the name recorded in the manifest;
* every local ``url(...)``/``@import`` reference in the collected CSS resolves
  to a hashed file the manifest knows about;
* the critical assets used by the templates are present.

It is a management command rather than a system check on purpose: development
and the test-suite use plain static storage and must never need a manifest.
"""

from __future__ import annotations

import hashlib
import json
import posixpath
import re
from pathlib import Path, PurePosixPath

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.test.utils import override_settings

MANIFEST_NAME = "staticfiles.json"
MANIFEST_VERSION = "1.1"
# Assets the public templates link directly; without them every page is broken.
REQUIRED_ASSETS = (
    "css/site.css",
    "js/site.js",
    "js/theme-init.js",
    "img/favicon.svg",
)
# ``ManifestStaticFilesStorage`` appends ``.<12 hex>`` before the extension (or
# at the end of a filename without one).
HASH_IN_NAME = re.compile(r"\.(?P<hash>[0-9a-f]{12})(?:\.[^/]*)?$")
PATHS_HASH = re.compile(r"[0-9a-f]{8,64}")
CSS_URL = re.compile(
    r"""url\(\s*(?P<quote>['"]?)(?P<url>[^'")]*)(?P=quote)\s*\)""", re.IGNORECASE
)
CSS_IMPORT = re.compile(
    r"""@import\s+(?P<quote>['"])(?P<url>[^'"]+)(?P=quote)""", re.IGNORECASE
)
URL_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
MAX_REPORTED_ERRORS = 40


def content_hash(path: Path) -> str:
    """Return the 12 hex characters Django uses for a collected file's name."""
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(256 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()[:12]


def resolve_inside(
    root: Path, value: str, label: str, errors: list[str]
) -> Path | None:
    """Resolve ``value`` below ``root``, refusing traversal and escapes.

    Returns ``None`` (after appending a message to ``errors``) when the path is
    empty, absolute, uses a backslash, contains ``..``, or resolves outside
    ``root`` — which also catches a symlink pointing out of ``STATIC_ROOT``.
    """
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}: empty path in the static manifest")
        return None
    if "\x00" in value:
        errors.append(f"{label}: path contains a NUL byte")
        return None
    if "\\" in value:
        errors.append(f"{label}: path {value!r} uses a backslash; expected '/'")
        return None
    if value.startswith("//") or re.match(r"^[A-Za-z]:", value):
        errors.append(f"{label}: path {value!r} is absolute and not allowed")
        return None
    pure = PurePosixPath(value)
    if pure.is_absolute():
        errors.append(f"{label}: path {value!r} is absolute and not allowed")
        return None
    if ".." in pure.parts:
        errors.append(f"{label}: path traversal ('..') is not allowed in {value!r}")
        return None
    candidate = (root / pure).resolve()
    if not candidate.is_relative_to(root):
        errors.append(
            f"{label}: path {value!r} resolves outside STATIC_ROOT ({candidate})"
        )
        return None
    return candidate


def expected_hashed_name(source: str, collected: str) -> re.Match[str] | None:
    """Match ``collected`` against the content-hashed shape derived from ``source``."""
    directory, base = posixpath.split(source)
    stem, extension = posixpath.splitext(base)
    prefix = f"{re.escape(directory)}/" if directory else ""
    pattern = rf"{prefix}{re.escape(stem)}\.[0-9a-f]{{12}}{re.escape(extension)}"
    return re.fullmatch(pattern, collected)


def css_references(css: str):
    """Yield every ``url(...)``/``@import`` target found in a stylesheet."""
    for pattern in (CSS_URL, CSS_IMPORT):
        for match in pattern.finditer(css):
            yield match.group("url").strip()


class Command(BaseCommand):
    help = (
        "Validate the collected production static manifest (staticfiles.json): "
        "hashed files, content hashes, CSS references and critical assets."
    )
    # A deployment check must not depend on unrelated system-check warnings.
    requires_system_checks: list[str] = []

    def add_arguments(self, parser):
        parser.add_argument(
            "--static-root",
            default=None,
            help=(
                "Directory holding the collected assets and staticfiles.json. "
                "Defaults to settings.STATIC_ROOT."
            ),
        )
        parser.add_argument(
            "--manifest",
            default=None,
            help=(
                "Manifest to validate; must live inside --static-root. Defaults "
                f"to {MANIFEST_NAME} in that directory."
            ),
        )
        parser.add_argument(
            "--collect",
            action="store_true",
            help=(
                "Run collectstatic first (which writes the manifest), then "
                "validate it. Requires the manifest static storage, i.e. DEBUG=False."
            ),
        )

    def handle(self, *args, **options):
        static_root = Path(options["static_root"] or settings.STATIC_ROOT).resolve()
        if options["collect"]:
            self.collect_static(static_root)
        manifest_path = self.manifest_path(static_root, options["manifest"])
        self.validate(static_root, manifest_path)

    # -- steps ---------------------------------------------------------------
    def collect_static(self, static_root: Path) -> None:
        backend = settings.STORAGES.get("staticfiles", {}).get("BACKEND", "")
        if "Manifest" not in backend:
            raise CommandError(
                "collectstatic would not write a manifest because the staticfiles "
                f"storage is '{backend}'. Run this with production settings "
                "(DEBUG=False) so the manifest static storage is selected."
            )
        self.stdout.write(f"Collecting static files into {static_root} ...")
        with override_settings(STATIC_ROOT=str(static_root)):
            call_command("collectstatic", interactive=False, verbosity=0)

    def manifest_path(self, static_root: Path, explicit: str | None) -> Path:
        if explicit:
            candidate = Path(explicit).resolve()
            if not candidate.is_relative_to(static_root):
                raise CommandError(
                    f"--manifest {candidate} must live inside STATIC_ROOT "
                    f"({static_root}); refusing to validate a manifest elsewhere."
                )
            return candidate
        return static_root / MANIFEST_NAME

    def validate(self, static_root: Path, manifest_path: Path) -> None:
        if not static_root.is_dir():
            raise CommandError(
                f"STATIC_ROOT {static_root} does not exist. Run "
                "`python manage.py collectstatic --noinput` first."
            )

        errors: list[str] = []
        document = self.read_manifest(manifest_path, errors)
        paths: dict[str, str] = {}
        version: object = None
        paths_hash: object = None
        if document is not None:
            paths, version, paths_hash = self.check_structure(document, errors)

        checked_files = css_files = css_refs = 0
        if paths:
            checked_files = self.check_entries(static_root, paths, errors)
            css_files, css_refs = self.check_stylesheets(static_root, paths, errors)
            self.check_required_assets(paths, errors)

        if errors:
            for error in errors[:MAX_REPORTED_ERRORS]:
                self.stderr.write(self.style.ERROR(f"  - {error}"))
            if len(errors) > MAX_REPORTED_ERRORS:
                self.stderr.write(
                    self.style.ERROR(
                        f"  ... and {len(errors) - MAX_REPORTED_ERRORS} more problem(s)"
                    )
                )
            raise CommandError(
                f"Static manifest check failed with {len(errors)} problem(s); "
                f"first problem: {errors[0]} Run `python manage.py collectstatic "
                "--noinput` on this release, validate again, and make sure "
                "STATIC_ROOT matches the directory WhiteNoise serves."
            )

        self.stdout.write(f"Static root: {static_root}")
        self.stdout.write(f"Manifest:    {manifest_path}")
        self.stdout.write(
            f"Manifest version {version} with {len(paths)} entries "
            f"(paths hash {paths_hash})."
        )
        self.stdout.write(
            f"Verified {checked_files} content-hashed files and {css_refs} local "
            f"CSS reference(s) in {css_files} stylesheet(s)."
        )
        self.stdout.write(f"Critical assets present: {', '.join(REQUIRED_ASSETS)}")
        self.stdout.write(
            self.style.SUCCESS(
                "Static manifest OK — the collected release can be served. "
                "Restart the application so WhiteNoise reloads the manifest."
            )
        )

    # -- validation ----------------------------------------------------------
    def read_manifest(self, manifest_path: Path, errors: list[str]) -> object | None:
        try:
            raw = manifest_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            errors.append(
                f"{manifest_path} is missing. collectstatic has not run for this "
                "release, or STATIC_ROOT points somewhere else."
            )
            return None
        except OSError as exc:
            errors.append(f"{manifest_path} cannot be read: {exc}")
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(
                f"{manifest_path} is not valid JSON "
                f"({exc.msg} at line {exc.lineno}, column {exc.colno})."
            )
            return None

    def check_structure(
        self, document: object, errors: list[str]
    ) -> tuple[dict[str, str], object, object]:
        if not isinstance(document, dict):
            errors.append("The manifest root must be a JSON object.")
            return {}, None, None

        version = document.get("version")
        if version != MANIFEST_VERSION:
            errors.append(
                f"Unsupported manifest version {version!r}; expected "
                f"{MANIFEST_VERSION!r} (the version Django 5.x writes)."
            )

        paths_hash = document.get("hash")
        if not isinstance(paths_hash, str) or not PATHS_HASH.fullmatch(paths_hash):
            errors.append(
                f"Manifest paths hash {paths_hash!r} is not a hex digest; this "
                "manifest was not written by collectstatic."
            )

        paths = document.get("paths")
        if not isinstance(paths, dict) or not paths:
            errors.append(
                'Manifest "paths" must be a non-empty object mapping source '
                "names to collected names."
            )
            return {}, version, paths_hash

        valid: dict[str, str] = {}
        for name, collected in paths.items():
            if isinstance(name, str) and isinstance(collected, str):
                valid[name] = collected
            else:
                errors.append(
                    f"Manifest entry {name!r}: {collected!r} must map a string "
                    "to a string."
                )
        return valid, version, paths_hash

    def check_entries(
        self, static_root: Path, paths: dict[str, str], errors: list[str]
    ) -> int:
        checked = 0
        for name, collected in paths.items():
            label = f"Manifest entry {name!r}"
            if resolve_inside(static_root, name, label, errors) is None:
                continue
            collected_path = resolve_inside(
                static_root, collected, f"{label} -> collected name", errors
            )
            if collected_path is None:
                continue

            match = expected_hashed_name(name, collected)
            recorded = HASH_IN_NAME.search(collected)
            if match is None or recorded is None:
                errors.append(
                    f"{label} points to {collected!r}, which is not the "
                    f"content-hashed name derived from {name!r}."
                )
                continue

            if not collected_path.is_file():
                errors.append(
                    f"{label}: collected file {collected!r} does not exist in "
                    "STATIC_ROOT."
                )
                continue

            actual_hash = content_hash(collected_path)
            if actual_hash != recorded.group("hash"):
                errors.append(
                    f"{label}: {collected!r} hashes to {actual_hash!r}, but its "
                    f"name and the manifest say {recorded.group('hash')!r}. "
                    "Re-run collectstatic; the file changed after collection."
                )
                continue
            checked += 1
        return checked

    def check_stylesheets(
        self, static_root: Path, paths: dict[str, str], errors: list[str]
    ) -> tuple[int, int]:
        hashed_names = set(paths.values())
        css_files = css_refs = 0
        for name, collected in sorted(paths.items()):
            if not collected.lower().endswith(".css"):
                continue
            css_files += 1
            css_path = static_root / collected
            try:
                css = css_path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                errors.append(f"{collected}: stylesheet is not valid UTF-8.")
                continue
            except OSError as exc:
                errors.append(f"{collected}: stylesheet cannot be read ({exc}).")
                continue

            for reference in css_references(css):
                if not reference or reference.startswith("#"):
                    continue
                if reference.startswith(("data:", "//")) or URL_SCHEME.match(reference):
                    continue  # External or embedded asset: nothing to resolve.
                css_refs += 1
                reference_path = reference.split("?")[0].split("#")[0]
                target_name = posixpath.normpath(
                    posixpath.join(posixpath.dirname(collected), reference_path)
                )
                label = f"{collected}: reference {reference!r}"
                target = resolve_inside(static_root, target_name, label, errors)
                if target is None:
                    continue
                if not target.is_file():
                    errors.append(
                        f"{label} does not exist; expected {target_name!r} in "
                        "STATIC_ROOT."
                    )
                    continue
                if target_name not in hashed_names:
                    errors.append(
                        f"{label} resolves to {target_name!r}, which is not a "
                        "content-hashed file listed in the manifest. collectstatic "
                        "did not rewrite this reference."
                    )
        return css_files, css_refs

    def check_required_assets(self, paths: dict[str, str], errors: list[str]) -> None:
        for name in REQUIRED_ASSETS:
            if name not in paths:
                errors.append(
                    f"Required asset {name!r} is missing from the manifest. The "
                    "public templates link it, so every page would fail."
                )
