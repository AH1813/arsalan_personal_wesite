"""Upload validators shared by the content models."""

from PIL import Image, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

ALLOWED_IMAGE_EXTENSIONS = ("jpg", "jpeg", "png", "webp")
#: Formats Pillow must actually decode for the extension to be believed.
ALLOWED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "WEBP"})
MAX_IMAGE_SIZE_MB = 4
MAX_IMAGE_SIZE = MAX_IMAGE_SIZE_MB * 1024 * 1024
#: Larger than any sane photograph for this site, small enough to be safe.
MAX_IMAGE_DIMENSION = 6000

validate_image_extension = FileExtensionValidator(
    allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
    message=(
        "Unsupported image type. Upload a JPG, PNG or WEBP file."
    ),
)


def validate_image_size(upload) -> None:
    """Reject oversized uploads before they reach the filesystem."""
    size = getattr(upload, "size", None)
    if size is not None and size > MAX_IMAGE_SIZE:
        raise ValidationError(
            f"Image is too large ({size / (1024 * 1024):.1f} MB). "
            f"The maximum size is {MAX_IMAGE_SIZE_MB} MB."
        )


def validate_image_content(upload) -> None:
    """Make sure the upload really is a decodable JPEG, PNG or WEBP image.

    The file extension alone is never trusted: the bytes are decoded with
    Pillow (already a dependency), the real format is checked, and the pixel
    dimensions are capped so a tiny compressed “decompression bomb” cannot be
    accepted.  Malformed, truncated or disguised files fail validation instead
    of being stored and served.
    """
    if not upload:
        return

    size = getattr(upload, "size", None)
    if size == 0:
        raise ValidationError("The uploaded image is empty.")

    def rewind() -> None:
        try:
            upload.seek(0)
        except (AttributeError, OSError):  # pragma: no cover - defensive
            pass

    rewind()
    try:
        with Image.open(upload) as image:
            image_format = (image.format or "").upper()
            width, height = image.size
            image.verify()
    except Image.DecompressionBombError:
        raise ValidationError(
            "This image has too many pixels to be processed safely."
        )
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise ValidationError(
            "This file is not a valid image. Upload a JPG, PNG or WEBP file."
        )
    finally:
        rewind()

    if image_format not in ALLOWED_IMAGE_FORMATS:
        raise ValidationError(
            f"Unsupported image format ({image_format or 'unknown'}). "
            "Upload a JPG, PNG or WEBP file."
        )
    if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
        raise ValidationError(
            f"Image dimensions are too large ({width}×{height} px). "
            f"The maximum is {MAX_IMAGE_DIMENSION}×{MAX_IMAGE_DIMENSION} px."
        )
