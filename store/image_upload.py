"""
Product photos uploaded from the admin panel.

The file is checked with Pillow (a real JPG/PNG/WEBP, not just a renamed file),
turned the right way up, scaled down to PRODUCT_IMAGE_MAX_SIDE and re-saved
under MEDIA_ROOT/products/ with a random name. Firestore only keeps the URL.
"""
import uuid
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

FOLDER = "products"
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}


class ImageUploadError(Exception):
    """Shown to the admin when an uploaded photo is rejected."""


SHARP_ZOOM_SIDE = 1000  # photos smaller than this cannot be zoomed much without blur


def save_product_image(upload) -> tuple[str, tuple[int, int]]:
    """Validate and store an uploaded photo; return (public URL, original size)."""
    max_mb = settings.PRODUCT_IMAGE_MAX_MB
    if upload.size > max_mb * 1024 * 1024:
        raise ImageUploadError(f"The image is too large. Please choose one under {max_mb} MB.")

    try:
        with Image.open(upload) as probe:
            probe.verify()  # catches truncated or fake image files
        upload.seek(0)
        image = Image.open(upload)
        image_format = image.format
        if image_format not in FORMATS:
            raise ImageUploadError("Please upload a JPG, PNG or WEBP image.")
        image.load()
    except ImageUploadError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        raise ImageUploadError("That file is not a valid image. Please upload a JPG, PNG or WEBP photo.")

    image = ImageOps.exif_transpose(image)  # phone photos keep their orientation
    original_size = image.size
    side = settings.PRODUCT_IMAGE_MAX_SIDE
    image.thumbnail((side, side))

    options = {"optimize": True}
    if image_format == "JPEG":
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        options.update(quality=85, progressive=True)
    elif image_format == "WEBP":
        options = {"quality": 85}

    folder = Path(settings.MEDIA_ROOT) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{FORMATS[image_format]}"
    image.save(folder / name, image_format, **options)
    return f"{settings.MEDIA_URL}{FOLDER}/{name}", original_size


def delete_product_image(url: str):
    """Remove a photo this module saved (static theme images are never touched)."""
    prefix = f"{settings.MEDIA_URL}{FOLDER}/"
    if not url or not url.startswith(prefix):
        return
    path = Path(settings.MEDIA_ROOT) / FOLDER / Path(url[len(prefix):]).name
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # file busy (e.g. being downloaded on Windows): leave it, nothing breaks
