"""
Designs and their colours.

One document in Firestore's `products` collection is one colour of one design,
with its own photo, sizes and stock:

    style        "crew-tee"          same for every colour of the design
    style_name   "Essential Crew Tee"
    color        "Navy"
    color_hex    "#1f2b47"           shown on the colour button

The shop shows one card per design and a button per colour. A product saved
without these fields is simply a design of its own.
"""
from django.utils.text import slugify

from . import firebase_service

SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "3XL"]


def key(product: dict) -> str:
    return product.get("style") or product["id"]


def title(product: dict) -> str:
    return product.get("style_name") or product.get("name", "")


def style_fields(design_name: str, color: str, color_hex: str) -> dict:
    """The fields that place a product among the other colours of its design."""
    return {
        "name": f"{design_name} - {color}" if color else design_name,
        "style": slugify(design_name) if color else "",
        "style_name": design_name if color else "",
        "color": color,
        "color_hex": color_hex if color else "",
    }


def in_stock(product: dict) -> bool:
    return any(firebase_service.size_stock_of(product).values())


def colors_of(product: dict, products: list[dict]) -> list[dict]:
    """Every colour of this product's design, in the order the shop shows them."""
    same = [p for p in products if key(p) == key(product)] or [product]
    return sorted(same, key=lambda p: (p.get("color_order", 99), p.get("color", "")))


def group(products: list[dict], everything: list[dict] | None = None) -> list[dict]:
    """
    One entry per design, in the order the products came. Each entry is the colour
    to show first (in stock if possible) with `title` and `colors` added. Pass
    `everything` when `products` is filtered, so the card still lists all colours.
    """
    designs: dict[str, list[dict]] = {}
    for product in products:
        designs.setdefault(key(product), []).append(product)
    everything = products if everything is None else everything
    cards = []
    for matches in designs.values():
        ranked = colors_of(matches[0], matches)
        lead = next((p for p in ranked if in_stock(p)), ranked[0])
        colors = colors_of(lead, everything)
        cards.append({**lead, "title": title(lead), "colors": colors if lead.get("color") else [],
                      "any_stock": any(in_stock(p) for p in colors)})
    return cards


def color_choices(products: list[dict]) -> list[tuple[str, str]]:
    """(name, hex) of every colour on sale, for the shop's colour filter."""
    found = {p["color"]: p.get("color_hex", "") for p in products if p.get("color")}
    return sorted(found.items())


def size_choices(products: list[dict]) -> list[str]:
    sizes = {size for p in products for size, left in firebase_service.size_stock_of(p).items() if left}
    sizes.discard(firebase_service.ONE_SIZE)
    return sorted(sizes, key=lambda s: (0, SIZE_ORDER.index(s)) if s in SIZE_ORDER else (1, int(s) if s.isdigit() else 0))
