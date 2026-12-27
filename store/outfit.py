"""
Outfit Builder (Mix & Match Studio): which products go in which slot, and
product photos with their plain studio background removed.

Cut-outs are made on request, so a photo uploaded in the admin panel shows up
in the builder by itself. Photos that cannot be cut out automatically (e.g. a
model wearing white on white) can have a hand-made cut-out in
static/img/outfit/<photo name>.png, which is used instead.
"""
import hashlib
import io
from functools import lru_cache
from pathlib import Path
from statistics import median

from django.conf import settings
from django.contrib.staticfiles import finders
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

from . import firebase_service, image_upload

SLOTS = [
    {"id": "top", "label": "Top", "categories": {
        "shirts", "t-shirts", "polo shirts", "sweatshirts", "hoodies", "sweaters", "jackets", "blazers"}},
    {"id": "bottom", "label": "Bottom", "categories": {
        "pants", "jeans", "trousers", "chinos", "joggers", "shorts"}},
    {"id": "shoes", "label": "Footwear", "categories": {
        "footwear", "shoes", "sneakers", "boots"}},
]

CUTOUT_SIDE = 800       # working size: sharp on screen, quick to process
BACKGROUND_TOLERANCE = 14  # how far (0-255) a pixel may be from the backdrop colour


def slot_of(product: dict) -> str | None:
    category = (product.get("category") or "").strip().lower()
    return next((s["id"] for s in SLOTS if category in s["categories"]), None)


def image_version(image_url: str) -> str:
    """Changes with the photo, so browsers can cache each cut-out for good."""
    return hashlib.sha1(image_url.encode()).hexdigest()[:10]


def _photo_bytes(image_url: str) -> bytes | None:
    """Read one of our own photos. Other sites' URLs are never fetched."""
    if image_url.startswith(image_upload.IMAGE_URL_PREFIX):
        found = image_upload.load_product_image(Path(image_url).stem)
        return found[0] if found else None
    if image_url.startswith(settings.STATIC_URL):
        path = finders.find(image_url[len(settings.STATIC_URL):])
        return Path(path).read_bytes() if path else None
    if image_url.startswith(settings.MEDIA_URL):
        path = Path(settings.MEDIA_ROOT) / image_upload.FOLDER / Path(image_url).name
        return path.read_bytes() if path.is_file() else None
    return None


def _backdrop(image):
    """The plain backdrop, rebuilt from the four corners (studio light fades across it)."""
    w, h = image.size
    c = max(min(w, h) // 25, 1)
    corners = Image.new("RGB", (2, 2))
    for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
        left, top = x * (w - c), y * (h - c)
        pixels = image.crop((left, top, left + c, top + c))
        colour = tuple(int(median(band.tobytes())) for band in pixels.split())
        corners.putpixel((x, y), colour)
    return corners.resize((w, h), Image.Resampling.BILINEAR)


def _garment_mask(image):
    """White where the garment is, or None if the photo has no plain backdrop."""
    r, g, b = ImageChops.difference(image, _backdrop(image)).split()
    distance = ImageChops.lighter(ImageChops.lighter(r, g), b)
    like_backdrop = distance.point(lambda v: 255 if v <= BACKGROUND_TOLERANCE else 0)
    # Only backdrop connected to the edge goes; a white print on a shirt stays.
    padded = ImageOps.expand(like_backdrop, 1, fill=255)
    ImageDraw.floodfill(padded, (0, 0), 128)
    mask = padded.point(lambda v: 0 if v == 128 else 255).crop((1, 1, image.width + 1, image.height + 1))
    mask = mask.filter(ImageFilter.MedianFilter(5))  # drops specks of noise
    covered = mask.histogram()[255] / (image.width * image.height)
    if not 0.03 < covered < 0.85:
        return None
    # Pull the edge in a little so no light rim of backdrop is left.
    return mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))


@lru_cache(maxsize=64)
def cutout(image_url: str) -> bytes | None:
    """The product photo as a trimmed transparent WEBP, or None to use the photo as it is."""
    if image_url.startswith(settings.STATIC_URL):
        hand_made = finders.find(f"img/outfit/{Path(image_url).stem}.png")
        data = Path(hand_made).read_bytes() if hand_made else _photo_bytes(image_url)
    else:
        data = _photo_bytes(image_url)
    if not data:
        return None

    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGBA")
    image.thumbnail((CUTOUT_SIDE, CUTOUT_SIDE))
    if image.getchannel("A").getextrema()[0] == 255:  # no transparency yet
        mask = _garment_mask(image.convert("RGB"))
        if mask is None:
            return None
        image.putalpha(mask)
    box = image.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return None
    buffer = io.BytesIO()
    image.crop(box).save(buffer, "WEBP", quality=88)
    return buffer.getvalue()


def builder_slots(products: list[dict]) -> list[dict]:
    """Slots with their in-stock products, ready for the page."""
    slots = [{"id": s["id"], "label": s["label"], "items": []} for s in SLOTS]
    by_id = {s["id"]: s for s in slots}
    for product in products:
        slot = slot_of(product)
        size_stock = firebase_service.size_stock_of(product)
        if slot and any(size_stock.values()):
            by_id[slot]["items"].append({
                "id": product["id"],
                "name": product.get("name", ""),
                "category": product.get("category", ""),
                "price": float(product.get("price", 0)),
                "sizes": [{"size": size, "stock": stock} for size, stock in size_stock.items()],
                "version": image_version(product.get("image_url") or ""),
            })
    return [s for s in slots if s["items"]]
