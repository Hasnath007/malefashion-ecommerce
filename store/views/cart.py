"""Shopping Cart: size-aware items, stock limits, guest-to-user merge."""
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .. import firebase_service
from ._common import base_context, safe_back, stock_of, to_int, user_email


def cart_key(product_id: str, size: str) -> str:
    return f"{product_id}__{size}"


def _normalize(cart: dict) -> dict:
    """Older carts were keyed by product id only; give every line a product_id and size."""
    fixed = {}
    for key, entry in cart.items():
        pid = entry.get("product_id") or key.split("__")[0]
        size = entry.get("size") or firebase_service.ONE_SIZE
        fixed[cart_key(pid, size)] = {**entry, "product_id": pid, "size": size}
    return fixed


def load_cart(request) -> dict:
    return _normalize(firebase_service.get_cart(user_email(request), request.session.get("cart", {})))


def save_cart(request, cart: dict):
    firebase_service.save_cart(user_email(request), request.session, cart)


def merge_guest_cart(request, email: str):
    """Move items a guest added before signing in into the user's saved cart."""
    guest = _normalize(request.session.pop("cart", None) or {})
    if not guest:
        return
    cart = _normalize(firebase_service.get_cart(email))
    for key, entry in guest.items():
        if key in cart:
            cart[key]["quantity"] = to_int(cart[key].get("quantity")) + to_int(entry.get("quantity"))
        else:
            cart[key] = entry
    firebase_service.save_cart(email, request.session, cart)
    refresh_cart(request, cart, notify=False)


def refresh_cart(request, cart: dict, notify=True):
    """
    Sync names/prices/images with the live catalog, drop deleted products and
    keep quantities within stock. Returns (line_items, subtotal).
    """
    changed = False
    products = {}
    for key in list(cart):
        pid = cart[key]["product_id"]
        if pid not in products:
            products[pid] = firebase_service.get_product(pid)
        product = products[pid]
        if not product or product.get("hidden"):
            cart.pop(key)
            changed = True
            if notify:
                messages.info(request, "An item that is no longer available was removed from your cart.")
            continue
        fresh = {
            "name": product.get("name", ""),
            "price": float(product.get("price", 0)),
            "image_url": product.get("image_url", ""),
        }
        if any(cart[key].get(k) != v for k, v in fresh.items()):
            cart[key].update(fresh)
            changed = True
        size = cart[key]["size"]
        allowed = stock_of(product, size)
        if to_int(cart[key].get("quantity")) > allowed:
            changed = True
            label = fresh["name"] if size == firebase_service.ONE_SIZE else f"{fresh['name']} (size {size})"
            if allowed <= 0:
                cart.pop(key)
                note = f"'{label}' is now out of stock and was removed from your cart."
            else:
                cart[key]["quantity"] = allowed
                note = f"'{label}' was reduced to the {allowed} left in stock."
            if notify:
                messages.info(request, note)
    if changed:
        save_cart(request, cart)

    items, subtotal = [], 0.0
    for key, entry in cart.items():
        qty = to_int(entry.get("quantity"), 1)
        price = float(entry.get("price", 0))
        product = products.get(entry["product_id"])
        subtotal += qty * price
        items.append({
            "key": key,
            "product_id": entry["product_id"],
            "size": entry["size"],
            "name": entry.get("name", ""),
            "price": price,
            "quantity": qty,
            "image_url": entry.get("image_url", ""),
            "line_total": qty * price,
            "max_qty": stock_of(product, entry["size"]),
        })
    return items, subtotal


def cart_view(request):
    cart = load_cart(request)
    items, subtotal = refresh_cart(request, cart)
    return render(request, "store/cart.html", base_context(request, cart_items=items, cart_subtotal=subtotal))


def _add_failed(request, text, back):
    """The rail asks for JSON and stays on the page; ordinary forms get a message and a redirect."""
    if wants_json(request):
        return JsonResponse({"ok": False, "message": text})
    messages.error(request, text)
    return back


def wants_json(request) -> bool:
    return request.headers.get("Accept", "").startswith("application/json")


@require_POST
def cart_add(request, product_id):
    product = firebase_service.get_product(product_id)
    if not product or product.get("hidden"):
        return _add_failed(request, "This product is no longer available.", redirect("catalog"))

    sizes = firebase_service.sizes_for(product)
    size = request.POST.get("size", "").strip() or (sizes[0] if len(sizes) == 1 else "")
    if size not in sizes:
        return _add_failed(request, "Please choose a size first.", redirect("product_detail", product_id=product_id))

    qty = max(to_int(request.POST.get("quantity"), 1), 1)
    cart = load_cart(request)
    key = cart_key(product_id, size)
    in_cart = to_int(cart.get(key, {}).get("quantity"))
    stock = stock_of(product, size)
    label = product.get("name") if size == firebase_service.ONE_SIZE else f"{product.get('name')} (size {size})"

    if in_cart + qty > stock:
        left = max(stock - in_cart, 0)
        if stock == 0:
            text = f"Sorry, '{label}' is out of stock."
        elif left == 0:
            text = f"You already have all {stock} available '{label}' in your cart."
        else:
            text = f"Only {left} more '{label}' can be added (stock limit)."
        return _add_failed(request, text, safe_back(request))

    if key in cart:
        cart[key]["quantity"] = to_int(cart[key].get("quantity")) + qty
    else:
        cart[key] = {
            "product_id": product_id,
            "size": size,
            "name": product.get("name", ""),
            "price": float(product.get("price", 0)),
            "quantity": qty,
            "image_url": product.get("image_url", ""),
        }
    save_cart(request, cart)
    if wants_json(request):
        return JsonResponse({
            "ok": True,
            "cart_count": sum(to_int(line.get("quantity")) for line in cart.values()),
            "cart_total": sum(float(line.get("price", 0)) * to_int(line.get("quantity")) for line in cart.values()),
            "left": stock - cart[key]["quantity"],
        })
    size_note = "" if size == firebase_service.ONE_SIZE else f" (Size {size})"
    messages.success(request, f"Added '{product.get('name')}'{size_note} to your cart.")
    if request.POST.get("buy_now"):
        return redirect("checkout")
    return safe_back(request)


@require_POST
def cart_update(request, item_key):
    cart = load_cart(request)
    if item_key not in cart:
        return redirect("cart")

    qty = to_int(request.POST.get("quantity"), 1)
    if qty <= 0:
        name = cart.pop(item_key).get("name", "Item")
        messages.info(request, f"Removed '{name}' from your cart.")
    else:
        pid = cart[item_key]["product_id"]
        allowed = stock_of(firebase_service.get_product(pid), cart[item_key]["size"])
        if qty > allowed:
            qty = max(allowed, 0)
            messages.error(request, f"Only {qty} available. Quantity adjusted.")
        else:
            messages.success(request, "Cart quantity updated.")
        if qty <= 0:
            cart.pop(item_key)
        else:
            cart[item_key]["quantity"] = qty
    save_cart(request, cart)
    return redirect("cart")


@require_POST
def cart_remove(request, item_key):
    cart = load_cart(request)
    if item_key in cart:
        name = cart.pop(item_key).get("name", "Item")
        save_cart(request, cart)
        messages.info(request, f"Removed '{name}' from your cart.")
    return redirect("cart")
