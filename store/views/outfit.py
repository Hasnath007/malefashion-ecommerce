"""Outfit Builder / Mix & Match Studio: combine a top, bottom and shoes, add them in one click."""
from django.contrib import messages
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET, require_POST

from .. import firebase_service, outfit
from ._common import base_context
from .cart import add_line, load_cart, save_cart
from .catalog import sort_products


def outfit_builder(request):
    slots = outfit.builder_slots(sort_products(firebase_service.list_products(), ""))
    for slot in slots:
        for item in slot["items"]:
            item["image"] = f"{reverse('outfit_cutout', args=[item['id']])}?v={item.pop('version')}"
            item["url"] = reverse("product_detail", args=[item["id"]])
    return render(request, "store/outfit.html", base_context(request, slots=slots))


@require_GET
@cache_control(public=True, max_age=60 * 60 * 24 * 30)
def outfit_cutout(request, product_id):
    """The product photo without its backdrop (or the plain photo if that is not possible)."""
    product = firebase_service.get_product(product_id)
    image_url = (product or {}).get("image_url")
    if not image_url:
        raise Http404("Image not found")
    data = outfit.cutout(image_url)
    if data is None:
        return redirect(image_url)
    return HttpResponse(data, content_type="image/webp")


@require_POST
def outfit_add(request):
    """Add the whole outfit, or nothing if any piece is unavailable."""
    picks = list(zip(request.POST.getlist("product_id"), request.POST.getlist("size")))
    if not 0 < len(picks) <= len(outfit.SLOTS):
        messages.error(request, "Please choose an outfit first.")
        return redirect("outfit")

    cart = load_cart(request)
    for product_id, size in picks:
        product = firebase_service.get_product(product_id) if product_id else None
        if not product:
            messages.error(request, "One of these items is no longer available. Please pick another.")
            return redirect("outfit")
        if size not in firebase_service.sizes_for(product):
            messages.error(request, f"Please choose a size for '{product.get('name')}'.")
            return redirect("outfit")
        problem = add_line(cart, product, size)
        if problem:
            messages.error(request, f"{problem} Nothing was added.")
            return redirect("outfit")
    save_cart(request, cart)
    messages.success(request, f"Your outfit ({len(picks)} item{'s' if len(picks) > 1 else ''}) is in the cart.")
    return redirect("cart")
