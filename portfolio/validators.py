"""Upload validators shared by the content models."""

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

ALLOWED_IMAGE_EXTENSIONS = ("jpg", "jpeg", "png", "webp")
MAX_IMAGE_SIZE_MB = 4
MAX_IMAGE_SIZE = MAX_IMAGE_SIZE_MB * 1024 * 1024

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
