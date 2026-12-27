"""
The clothing rail on the home page: which products hang on it, and their photos
with the plain backdrop removed.

The admin ticks "Show on the home page rail" on a product (field `on_rail`). A
product may also carry a hand-made cut-out (field `cutout_url`), used as it is.

Cut-outs are made on request from the normal product photo, so a photo uploaded
in the admin panel shows up on the rail by itself. A photo that cannot be cut out
cleanly (busy background, or worn by a model on a street) is simply left off.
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

TOPS = {"shirts", "t-shirts", "polo shirts", "sweatshirts", "hoodies", "sweaters", "jackets", "blazers"}
BOTTOMS = {"pants", "jeans", "trousers", "chinos", "joggers"}
SHOES = {"shoes", "footwear"}
MAX_ITEMS = 20
CUTOUT_SIDE = 1100         # sharp on the rail, still quick to load
SMALL_PHOTO = 600          # smaller photos are enlarged smoothly before cutting
MIN_PHOTO = 250            # anything smaller is too blurry to show this large
BACKGROUND_TOLERANCE = 14  # how far (0-255) a pixel may be from the backdrop colour
SHADOW_DEPTH = 70          # a soft shadow is a little darker than the backdrop, in the same tint
MIN_SYMMETRY = 0.86         # hanging or flat clothes mirror well; a person wearing them does not


def _category(product: dict) -> str:
    return (product.get("category") or "").strip().lower()


def hangs(product: dict) -> bool:
    """Clothes that are in stock; shoes and ties cannot hang on a rail."""
    return bool(product.get("image_url")) and _category(product) in TOPS | BOTTOMS \
        and any(firebase_service.size_stock_of(product).values())


def pick(products: list[dict]) -> list[dict]:
    """The garments the admin chose; until any is chosen, everything that can hang."""
    can_hang = [p for p in products if hangs(p)]
    return [p for p in can_hang if p.get("on_rail")] or can_hang


def is_bottom(product: dict) -> bool:
    return _category(product) in BOTTOMS


def is_shoe(product: dict) -> bool:
    return _category(product) in SHOES


def on_shelf(product: dict) -> bool:
    """Shoes and rolled ties stand on a wooden shelf; everything else hangs."""
    return is_shoe(product) or _category(product) == "ties"


def version(product: dict) -> str:
    """Changes with the photo, so browsers can keep each cut-out for good."""
    source = product.get("cutout_url") or product.get("image_url")
    return hashlib.sha1(f"rail1:{source}".encode()).hexdigest()[:10]


def cutout_of(product: dict) -> bytes | None:
    if product.get("cutout_url"):
        return _ready_made(product["cutout_url"])
    return cutout(product["image_url"]) if product.get("image_url") else None


@lru_cache(maxsize=16)
def _ready_made(url: str) -> bytes | None:
    return _photo_bytes(url)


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
        corners.putpixel((x, y), tuple(int(median(band.tobytes())) for band in pixels.split()))
    return corners.resize((w, h), Image.Resampling.BILINEAR)


def _garment_mask(image):
    """White where the garment is, or None if the photo has no plain backdrop."""
    r, g, b = ImageChops.difference(image, _backdrop(image)).split()
    distance = ImageChops.lighter(ImageChops.lighter(r, g), b)
    like_backdrop = distance.point(lambda v: 255 if v <= BACKGROUND_TOLERANCE else 0)
    like_backdrop = ImageChops.lighter(like_backdrop, _shadow(image))
    # Only backdrop connected to the edge goes; a white print on a shirt stays.
    padded = ImageOps.expand(like_backdrop, 1, fill=255)
    ImageDraw.floodfill(padded, (0, 0), 128)
    mask = padded.point(lambda v: 0 if v == 128 else 255).crop((1, 1, image.width + 1, image.height + 1))
    mask = mask.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))  # drops specks and thin shadows
    mask = _largest_piece(mask)
    if mask is None or _symmetry(mask) < MIN_SYMMETRY:
        return None
    # Pull the edge in a little so no light rim of backdrop is left.
    return mask.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(2))


def _shadow(image):
    """White where a pixel is only the backdrop made darker: same tint, less light."""
    drops = [ImageChops.subtract(b, p) for p, b in zip(image.split(), _backdrop(image).split())]
    most = ImageChops.lighter(ImageChops.lighter(*drops[:2]), drops[2])
    least = ImageChops.darker(ImageChops.darker(*drops[:2]), drops[2])
    shaded = most.point(lambda v: 255 if 0 < v <= SHADOW_DEPTH else 0)
    same_tint = ImageChops.subtract(most, least).point(lambda v: 255 if v <= 9 else 0)
    return ImageChops.darker(shaded, same_tint)


def _symmetry(mask) -> float:
    """How well the outline matches its own mirror image (0 to 1)."""
    shape = mask.crop(mask.getbbox()).resize((96, 96), Image.Resampling.BOX).point(lambda v: 255 if v > 127 else 0)
    mirror = ImageOps.mirror(shape)
    both = ImageChops.darker(shape, mirror).histogram()[255]
    either = ImageChops.lighter(shape, mirror).histogram()[255]
    return both / either if either else 0.0


def _largest_piece(mask):
    """Keep only the garment itself, not loose shadows or props beside it."""
    small = mask.resize((mask.width // 4 or 1, mask.height // 4 or 1), Image.Resampling.NEAREST).point(lambda v: 255 if v else 0)
    best, best_size, area = None, 0, small.width * small.height
    for _ in range(12):
        data = small.tobytes()
        start = data.find(b"\xff")
        if start < 0:
            break
        ImageDraw.floodfill(small, (start % small.width, start // small.width), 1)
        size = small.histogram()[1]
        if size > best_size:
            best, best_size = small.point(lambda v: 255 if v == 1 else 0), size
        small = small.point(lambda v: 0 if v == 1 else v)
    if best is None or not 0.12 < best_size / area < 0.85:
        return None
    keep = best.filter(ImageFilter.MaxFilter(3)).resize(mask.size, Image.Resampling.NEAREST)
    return ImageChops.darker(mask, keep)


def _spread_colour(image):
    """Continue the cloth colour past its edge, so the 3D shape never shows a pale outline."""
    cloth = image.convert("RGBa")
    result = Image.new("RGBA", image.size)
    for step in (64, 16, 4):
        small = cloth.resize((max(image.width // step, 1), max(image.height // step, 1)), Image.Resampling.BOX)
        layer = small.resize(image.size, Image.Resampling.BILINEAR).convert("RGBA")
        layer.putalpha(layer.getchannel("A").point(lambda v: min(v * 12, 255)))
        result.alpha_composite(layer)
    solid = image.copy()
    solid.putalpha(image.getchannel("A").point(lambda v: 255 if v > 250 else 0))
    result.alpha_composite(solid)
    result.putalpha(image.getchannel("A"))
    return result


@lru_cache(maxsize=48)
def cutout(image_url: str) -> bytes | None:
    """The product photo as a trimmed transparent WEBP, or None if it cannot be cut out."""
    data = _photo_bytes(image_url)
    if not data:
        return None
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGBA")
    if min(image.size) < MIN_PHOTO:
        return None
    if max(image.size) < SMALL_PHOTO:
        image = image.resize((image.width * 3, image.height * 3), Image.Resampling.LANCZOS)
        image = image.filter(ImageFilter.UnsharpMask(radius=2.4, percent=90, threshold=2))
    image.thumbnail((CUTOUT_SIDE, CUTOUT_SIDE))
    if image.getchannel("A").getextrema()[0] == 255:  # no transparency yet
        mask = _garment_mask(image.convert("RGB"))
        if mask is None:
            return None
        image.putalpha(mask)
    box = image.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    if not box:
        return None
    box = (max(box[0] - 6, 0), max(box[1] - 6, 0), min(box[2] + 6, image.width), min(box[3] + 6, image.height))
    buffer = io.BytesIO()
    _spread_colour(image.crop(box)).save(buffer, "WEBP", quality=88, exact=True)
    return buffer.getvalue()
