from django import template

register = template.Library()


@register.filter
def small(url):
    """The light copy of a product photo, for cards and phones."""
    from store.image_upload import small_url
    return small_url(url)


@register.filter
def stars(rating):
    """Turn a 0-5 rating into five Font Awesome icon names (full, half, empty)."""
    try:
        value = float(rating)
    except (TypeError, ValueError):
        value = 0.0
    icons = []
    for i in range(1, 6):
        if value >= i:
            icons.append("fa-star")
        elif value >= i - 0.5:
            icons.append("fa-star-half-o")
        else:
            icons.append("fa-star-o")
    return icons


@register.filter
def needs_size(product):
    """True when the shopper must pick a size before adding to cart."""
    from store.firebase_service import ONE_SIZE, sizes_for
    sizes = sizes_for(product)
    return not (len(sizes) == 1 and sizes[0] == ONE_SIZE)


@register.filter
def status_class(status):
    """CSS modifier for order/payment status badges."""
    return {
        "Pending": "warn", "Pending Verification": "warn",
        "Processing": "info", "Shipped": "info", "Cash on Delivery": "info",
        "Delivered": "ok", "Verified": "ok", "Paid": "ok",
        "Cancelled": "bad", "Rejected": "bad",
    }.get(status, "info")


@register.simple_tag(takes_context=True)
def query_with(context, **changes):
    """Current query string with some filters changed ('' removes a filter)."""
    params = context["request"].GET.copy()
    for key, value in changes.items():
        if value in ("", None):
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode()
    return f"?{encoded}" if encoded else "?"


@register.simple_tag
def hanging(category="", count=5):
    """Garments for the wall: one per design, then more colours if a category has few designs. Shoes and ties only for their own category."""
    from store import designs, rail
    from store.firebase_service import list_products
    from store.views.catalog import sort_products, spread_categories
    products = [p for p in sort_products(list_products(category=category), "") if p.get("cutout_url") and (category or not rail.on_shelf(p))]
    leads = designs.group(products)
    if not category:
        leads = spread_categories(leads)
    shown = {p["id"] for p in leads}
    row = leads + [p for p in products if category and p["id"] not in shown]
    return [{"image": p["cutout_url"], "bottom": rail.is_bottom(p), "shelf": rail.on_shelf(p)} for p in row[:count]]
