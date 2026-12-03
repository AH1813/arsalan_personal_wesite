"""Upload validation: real decoding, format, size and dimension limits."""

from __future__ import annotations

from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from portfolio.models import Article, Project, SiteSettings
from portfolio.validators import (
    MAX_IMAGE_DIMENSION,
    MAX_IMAGE_SIZE,
    validate_image_content,
    validate_image_size,
)

from .factories import SiteTestCase, make_article, make_project


def image_bytes(image_format: str = "PNG", size=(60, 40)) -> bytes:
    from PIL import Image

    buffer = BytesIO()
    mode = "RGB" if image_format in {"JPEG", "WEBP"} else "RGBA"
    Image.new(mode, size, (120, 90, 40)).save(buffer, format=image_format)
    return buffer.getvalue()


def upload(data: bytes, name: str = "cover.png") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, data, content_type="image/png")


class ImageContentValidatorTests(SimpleTestCase):
    def test_valid_formats_are_accepted(self):
        for image_format in ("PNG", "JPEG", "WEBP"):
            with self.subTest(image_format=image_format):
                validate_image_content(upload(image_bytes(image_format)))

    def test_disguised_non_image_is_rejected(self):
        with self.assertRaisesMessage(ValidationError, "not a valid image"):
            validate_image_content(upload(b"just some text, not an image"))

    def test_truncated_image_is_rejected(self):
        data = image_bytes("PNG")
        with self.assertRaises(ValidationError):
            validate_image_content(upload(data[: len(data) // 3]))

    def test_unlisted_format_is_rejected(self):
        buffer = BytesIO()
        from PIL import Image

        Image.new("RGB", (40, 40), (10, 20, 30)).save(buffer, format="GIF")
        with self.assertRaisesMessage(ValidationError, "Unsupported image format"):
            validate_image_content(upload(buffer.getvalue()))

    def test_empty_file_is_rejected(self):
        with self.assertRaisesMessage(ValidationError, "empty"):
            validate_image_content(upload(b""))

    def test_oversized_dimensions_are_rejected(self):
        data = image_bytes("PNG", size=(MAX_IMAGE_DIMENSION + 1, 8))
        with self.assertRaisesMessage(ValidationError, "dimensions are too large"):
            validate_image_content(upload(data))

    def test_reader_is_rewound_for_the_storage_backend(self):
        file = upload(image_bytes("PNG"))
        file.read()
        validate_image_content(file)
        self.assertEqual(file.tell(), 0)
        self.assertTrue(file.read())

    def test_size_limit(self):
        oversized = upload(b"x" * (MAX_IMAGE_SIZE + 1))
        with self.assertRaisesMessage(ValidationError, "too large"):
            validate_image_size(oversized)
        validate_image_size(upload(b"x" * 1024))


class ModelUploadValidationTests(SiteTestCase):
    def _assert_field_rejects(self, instance, field: str, data: bytes):
        setattr(instance, field, upload(data))
        with self.assertRaises(ValidationError) as context:
            instance.full_clean()
        self.assertIn(field, context.exception.message_dict)

    def _assert_field_accepts(self, instance, field: str):
        setattr(instance, field, upload(image_bytes("PNG")))
        instance.full_clean()  # must not raise

    def test_project_cover_image(self):
        project = make_project(title="Upload Project")
        self._assert_field_rejects(project, "cover_image", b"not an image")
        self._assert_field_accepts(project, "cover_image")

    def test_article_cover_image(self):
        article = make_article(title="Upload Article")
        self._assert_field_rejects(article, "cover_image", b"not an image")
        self._assert_field_accepts(article, "cover_image")

    def test_site_settings_social_image(self):
        site = SiteSettings.load()
        self._assert_field_rejects(site, "og_image", b"not an image")
        self._assert_field_accepts(site, "og_image")

    def test_every_image_field_uses_the_content_validator(self):
        from portfolio.validators import validate_image_content

        for model, field in (
            (Project, "cover_image"),
            (Article, "cover_image"),
            (SiteSettings, "og_image"),
        ):
            with self.subTest(model=model.__name__, field=field):
                validators = model._meta.get_field(field).validators
                self.assertIn(validate_image_content, validators)
