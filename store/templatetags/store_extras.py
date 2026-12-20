from django import template

register = template.Library()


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
