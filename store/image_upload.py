"""
Product photos uploaded from the admin panel.

The file is checked with Pillow (a real JPG/PNG/WEBP, not just a renamed file),
turned the right way up, scaled down to PRODUCT_IMAGE_MAX_SIDE and re-encoded.

Where it is kept:
- With Firebase: in the Firestore collection "product_images" (one document
  per photo, kept under Firestore's 1 MB limit), served at /images/<id>.<ext>.
  Free hosts such as Render wipe their disk on restart; Firestore does not.
- Without Firebase (local demo mode): in MEDIA_ROOT/products/.
"""
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from . import firebase_service

FOLDER = "products"
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
CONTENT_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
COLLECTION = "product_images"
SMALL_COLLECTION = "product_images_small"  # light copies for phones and product cards
SMALL_SIDE = 640
IMAGE_URL_PREFIX = "/images/"
FIRESTORE_LIMIT = 900_000  # bytes; a Firestore document may hold at most 1 MiB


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

    data, image_format = _encode(image, image_format)
    return store_image(data, FORMATS[image_format], image.size), original_size


def store_image(data: bytes, ext: str, size: tuple[int, int]) -> str:
    """Keep ready-made image bytes as they are; return the public URL."""
    image_id = uuid.uuid4().hex

    db = firebase_service.get_firestore()
    if db is not None:
        db.collection(COLLECTION).document(image_id).set({
            "data": data,
            "content_type": CONTENT_TYPES[ext],
            "ext": ext,
            "size": list(size),
            "created_at": datetime.now(timezone.utc),
        })
        return f"{IMAGE_URL_PREFIX}{image_id}.{ext}"

    folder = Path(settings.MEDIA_ROOT) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{image_id}.{ext}").write_bytes(data)
    return f"{settings.MEDIA_URL}{FOLDER}/{image_id}.{ext}"


def _save(image, image_format: str, **options) -> bytes:
    if image_format == "JPEG" and image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, image_format, **options)
    return buffer.getvalue()


def _encode(image, image_format: str) -> tuple[bytes, str]:
    """Encode the photo, stepping down quality/size until it fits FIRESTORE_LIMIT."""
    first = {
        "JPEG": {"quality": 85, "optimize": True, "progressive": True},
        "WEBP": {"quality": 85},
        "PNG": {"optimize": True},
    }[image_format]
    data = _save(image, image_format, **first)
    if len(data) <= FIRESTORE_LIMIT:
        return data, image_format
    # Too big (usually a large PNG photo): WEBP keeps transparency and is much smaller.
    for side, quality in ((None, 82), (None, 70), (1200, 70), (900, 65), (700, 60)):
        smaller = image
        if side and max(image.size) > side:
            smaller = image.copy()
            smaller.thumbnail((side, side))
        data = _save(smaller, "WEBP", quality=quality)
        if len(data) <= FIRESTORE_LIMIT:
            return data, "WEBP"
    raise ImageUploadError("This photo could not be made small enough. Please try a different one.")


def load_product_image(image_id: str) -> tuple[bytes, str] | None:
    """Return (bytes, content type) for a photo stored in Firestore."""
    db = firebase_service.get_firestore()
    if db is None:
        return None
    doc = db.collection(COLLECTION).document(image_id).get()
    if not doc.exists:
        return None
    record = doc.to_dict()
    return bytes(record["data"]), record.get("content_type", "image/jpeg")


def small_url(url: str) -> str:
    """Address of the light copy of a photo, for cards and phones."""
    return f"{url}?small=1" if url and url.startswith(IMAGE_URL_PREFIX) and "?" not in url else url


def load_small_image(image_id: str) -> tuple[bytes, str] | None:
    """The light copy of a photo. It is made once, then kept in Firestore."""
    db = firebase_service.get_firestore()
    if db is None:
        return None
    ref = db.collection(SMALL_COLLECTION).document(image_id)
    doc = ref.get()
    if doc.exists:
        return bytes(doc.to_dict()["data"]), "image/webp"
    full = load_product_image(image_id)
    if full is None:
        return None
    with Image.open(io.BytesIO(full[0])) as image:
        image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
    image.thumbnail((SMALL_SIDE, SMALL_SIDE), Image.Resampling.LANCZOS)
    data = _save(image, "WEBP", quality=80)
    ref.set({"data": data})
    return data, "image/webp"


def delete_product_image(url: str):
    """Remove a photo this module saved (static theme images are never touched)."""
    if url and url.startswith(IMAGE_URL_PREFIX):
        image_id = Path(url[len(IMAGE_URL_PREFIX):]).stem
        db = firebase_service.get_firestore()
        if db is not None and image_id.isalnum():
            db.collection(COLLECTION).document(image_id).delete()
            db.collection(SMALL_COLLECTION).document(image_id).delete()
        return
    prefix = f"{settings.MEDIA_URL}{FOLDER}/"
    if not url or not url.startswith(prefix):
        return
    path = Path(settings.MEDIA_ROOT) / FOLDER / Path(url[len(prefix):]).name
    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass  # file busy (e.g. being downloaded on Windows): leave it, nothing breaks
