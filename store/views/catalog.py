"""Product Catalog: home, browse/search/filter/sort, product details, newsletter."""
import re

from django.contrib import messages
from functools import lru_cache

from django.http import Http404, HttpResponse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET
from django.shortcuts import render
from django.views.decorators.http import require_POST

from .. import firebase_service, image_upload
from ._common import base_context, safe_back, to_float

PRICE_RANGES = [
    ("", "1000", "Under ৳1,000"),
    ("1000", "2000", "৳1,000 - ৳2,000"),
    ("2000", "3000", "৳2,000 - ৳3,000"),
    ("3000", "4000", "৳3,000 - ৳4,000"),
    ("4000", "", "৳4,000+"),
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
    """Sample catalog order (shirts, tees, ... footwear); admin-added products after."""
    pid = product.get("id", "")
    return (0, _FEATURED_ORDER[pid]) if pid in _FEATURED_ORDER else (1, product.get("name", "").lower())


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


def home(request):
    products = sort_products(firebase_service.list_products(), "rating")[:8]
    return render(request, "store/home.html", base_context(request, featured_products=products))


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

    all_products = firebase_service.list_products()
    category_counts = {}
    for p in all_products:
        if p.get("category"):
            category_counts[p["category"]] = category_counts.get(p["category"], 0) + 1

    return render(request, "store/catalog.html", base_context(
        request,
        products=sort_products(products, sort),
        categories=sorted(category_counts.items()),
        total_count=len(all_products),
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
    related = [
        p for p in firebase_service.list_products(category=product.get("category", ""))
        if p["id"] != product_id
    ][:4]
    return render(request, "store/product_detail.html", base_context(
        request,
        product=product,
        sizes=firebase_service.sizes_for(product),
        size_stock=list(firebase_service.size_stock_of(product).items()),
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


@lru_cache(maxsize=48)
def _cached_image(image_id: str):
    return image_upload.load_product_image(image_id)


@require_GET
@cache_control(public=True, max_age=60 * 60 * 24 * 365, immutable=True)
def product_image(request, image_id, ext):
    """Serve an admin-uploaded product photo stored in Firestore.
    Every upload gets a new random id, so browsers may cache it forever."""
    if not re.fullmatch(r"[0-9a-f]{32}", image_id):
        raise Http404("Image not found")
    found = _cached_image(image_id)
    if not found:
        raise Http404("Image not found")
    data, content_type = found
    return HttpResponse(data, content_type=content_type)
