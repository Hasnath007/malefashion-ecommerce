"""Product Catalog: home, browse/search/filter/sort, product details, newsletter."""
import re
from functools import lru_cache

from django.conf import settings
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET, require_POST

from .. import designs, firebase_service, image_upload, rail, size_guide
from ._common import base_context, safe_back, to_float

PRICE_RANGES = [
    ("", "1000", "Under ৳1,000"),
    ("1000", "2000", "৳1,000 - ৳2,000"),
    ("2000", "3000", "৳2,000 - ৳3,000"),
    ("3000", "", "৳3,000+"),
]

RATING_OPTIONS = [("4.8", "4.8 ★ & up"), ("4.6", "4.6 ★ & up"), ("4.5", "4.5 ★ & up")]

SORT_OPTIONS = [
    ("", "Featured"),
    ("price_asc", "Price: Low to High"),
    ("price_desc", "Price: High to Low"),
    ("rating", "Top Rated"),
    ("name", "Name: A to Z"),
]


_FEATURED_ORDER = {p["id"]: i for i, p in enumerate(firebase_service.SAMPLE_PRODUCTS)}


def _featured_key(product):
    """The shop's own order of designs; admin-added products after."""
    pid = product.get("id", "")
    if "style_order" in product:
        return (0, product["style_order"], product.get("color_order", 99))
    return (1, _FEATURED_ORDER[pid]) if pid in _FEATURED_ORDER else (2, product.get("name", "").lower())


def sort_products(products, sort):
    if sort == "price_asc":
        return sorted(products, key=lambda p: float(p.get("price", 0)))
    if sort == "price_desc":
        return sorted(products, key=lambda p: float(p.get("price", 0)), reverse=True)
    if sort == "rating":
        return sorted(products, key=lambda p: float(p.get("rating", 0)), reverse=True)
    if sort == "name":
        return sorted(products, key=lambda p: p.get("name", "").lower())
    return sorted(products, key=_featured_key)


def _rail_item(design):
    """What the 3D rail needs to show and sell one design in all its colours."""
    colors = [p for p in design["colors"] or [design] if rail.hangs(p)]
    colors.sort(key=lambda p: p["id"] != design["id"])  # the colour that hangs there first
    return {
        "name": design["title"],
        "category": design.get("category", ""),
        "about": design.get("description", ""),
        "bottom": rail.is_bottom(design),
        "colors": [{
            "color": p.get("color", ""),
            "hex": p.get("color_hex", ""),
            "price": float(p.get("price", 0)),
            "sizes": list(firebase_service.size_stock_of(p).items()),
            "photo": p["image_url"],
            "cutout": _cutout_url(p),
            "side": p.get("side_url", ""), "turn": p.get("turn_url", ""),  # ready-made turned pictures for phones
            "url": reverse("product_detail", args=[p["id"]]),
            "add": reverse("cart_add", args=[p["id"]]),
        } for p in colors],
    }


def _cutout_url(product):
    if product.get("cutout_url", "").startswith("/"):
        return product["cutout_url"]
    return f"{reverse('rail_cutout', args=[product['id']])}?v={rail.version(product)}"


def spread_categories(products):
    """Take turns between categories, so neighbours on the rail are not all alike."""
    groups = {}
    for product in products:
        groups.setdefault(product.get("category"), []).append(product)
    mixed = []
    while any(groups.values()):
        mixed += [group.pop(0) for group in groups.values() if group]
    return mixed


def home(request):
    products = firebase_service.list_products()
    cards = designs.group(sort_products(products, ""))
    hanging = spread_categories(designs.group(rail.pick(sort_products(products, "")), products))
    counts = {}
    for card in cards:
        if card.get("category"):
            kind = counts.setdefault(card["category"], {
                "name": card["category"], "count": 0, "image": card["image_url"], "cutout": card.get("cutout_url", ""),
                "bottom": rail.is_bottom(card), "shelf": rail.on_shelf(card),
            })
            kind["count"] += 1
    return render(request, "store/home.html", base_context(
        request,
        rail_items=[_rail_item(d) for d in hanging[:rail.MAX_ITEMS]],
        categories=list(counts.values()),
        shoes=[c for c in cards if rail.is_shoe(c)],
        featured_products=sort_products([c for c in cards if not rail.is_shoe(c)], "rating")[:8],
        design_count=len(cards),
        inside_fee=settings.DELIVERY_FEE_INSIDE_DHAKA,
        outside_fee=settings.DELIVERY_FEE_OUTSIDE_DHAKA,
    ))


@require_GET
def about(request):
    return render(request, "store/about.html", base_context(request))


@require_GET
@cache_control(public=True, max_age=60 * 60 * 24 * 30)
def rail_cutout(request, product_id):
    """The product photo without its backdrop, for the rail."""
    product = firebase_service.get_product(product_id)
    data = rail.cutout_of(product) if product else None
    if data is None:
        raise Http404("This photo cannot hang on the rail")
    return HttpResponse(data, content_type="image/webp")


def catalog(request):
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    max_price_raw = request.GET.get("max_price", "").strip()
    min_price_raw = request.GET.get("min_price", "").strip()
    min_rating_raw = request.GET.get("min_rating", "").strip()
    sort = request.GET.get("sort", "").strip()

    products = firebase_service.list_products(
        search=search,
        category=category,
        max_price=to_float(max_price_raw),
        min_rating=to_float(min_rating_raw),
    )
    min_price = to_float(min_price_raw)
    if min_price is not None:
        products = [p for p in products if float(p.get("price", 0)) >= min_price]

    color = request.GET.get("color", "").strip()
    if color:
        products = [p for p in products if p.get("color", "").lower() == color.lower()]
    size = request.GET.get("size", "").strip()
    if size:
        products = [p for p in products if firebase_service.size_stock_of(p).get(size)]

    all_products = firebase_service.list_products()
    all_designs = designs.group(all_products)
    category_counts = {}
    for p in all_designs:
        if p.get("category"):
            category_counts[p["category"]] = category_counts.get(p["category"], 0) + 1

    cards = sort_products(designs.group(sort_products(products, ""), all_products), sort)
    design_count = len(cards)
    if category and design_count == 1 and len(products) > 1:
        # a category with a single design: a card for every colour instead of one lonely card
        cards = [{**p, "title": designs.title(p), "any_stock": designs.in_stock(p)}
                 for p in designs.colors_of(cards[0], products)]

    return render(request, "store/catalog.html", base_context(
        request,
        products=cards,
        design_count=design_count,
        colors=designs.color_choices(all_products),
        selected_color=color,
        sizes=designs.size_choices(all_products),
        selected_size=size,
        categories=sorted(category_counts.items()),
        total_count=len(all_designs),
        price_ranges=PRICE_RANGES,
        rating_options=RATING_OPTIONS,
        min_price=min_price_raw,
        search=search,
        selected_category=category,
        max_price=max_price_raw,
        min_rating=min_rating_raw,
        sort=sort,
        sort_options=SORT_OPTIONS,
    ))


def product_detail(request, product_id):
    product = firebase_service.get_product(product_id)
    if not product:
        raise Http404("Product not found")
    everything = firebase_service.list_products()
    others = [p for p in everything if designs.key(p) != designs.key(product)]
    related = designs.group(sorted(sort_products(others, ""), key=lambda p: p.get("category") != product.get("category")))[:4]
    sizes = firebase_service.sizes_for(product)
    return render(request, "store/product_detail.html", base_context(
        request,
        product=product,
        title=designs.title(product),
        colors=[{**p, "sold_out": not designs.in_stock(p)} for p in designs.colors_of(product, everything)] if product.get("color") else [],
        sizes=sizes,
        size_stock=list(firebase_service.size_stock_of(product).items()),
        size_guide=size_guide.for_product(product, sizes),
        inside_fee=settings.DELIVERY_FEE_INSIDE_DHAKA,
        outside_fee=settings.DELIVERY_FEE_OUTSIDE_DHAKA,
        related_products=related,
    ))


@require_POST
def newsletter_subscribe(request):
    email = request.POST.get("email", "").strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        messages.error(request, "Please enter a valid email address.")
    elif firebase_service.subscribe_newsletter(email):
        messages.success(request, "Thanks! You're subscribed to our newsletter.")
    else:
        messages.info(request, "This email is already subscribed.")
    return safe_back(request, "home")


@lru_cache(maxsize=200)
def _cached_image(image_id: str, small: bool = False):
    return image_upload.load_small_image(image_id) if small else image_upload.load_product_image(image_id)


@require_GET
@cache_control(public=True, max_age=60 * 60 * 24 * 365, immutable=True)
def product_image(request, image_id, ext):
    """Serve an admin-uploaded product photo stored in Firestore.
    Every upload gets a new random id, so browsers may cache it forever."""
    if not re.fullmatch(r"[0-9a-f]{32}", image_id):
        raise Http404("Image not found")
    found = _cached_image(image_id, "small" in request.GET)
    if not found:
        raise Http404("Image not found")
    data, content_type = found
    return HttpResponse(data, content_type=content_type)
