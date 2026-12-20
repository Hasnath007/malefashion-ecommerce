"""Admin / Seller panel: products, stock, and order + payment management."""
import math

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .. import auth_service, firebase_service
from ..image_upload import SHARP_ZOOM_SIDE, ImageUploadError, delete_product_image, save_product_image
from .catalog import sort_products
from ._common import admin_required, base_context, current_user, is_admin, to_float, to_int


def admin_login_view(request):
    if is_admin(current_user(request)):
        return redirect("admin_dashboard")

    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        try:
            authenticated = auth_service.sign_in(email, password)
        except auth_service.AuthError as exc:
            messages.error(request, str(exc))
            return render(request, "store/admin_login.html", base_context(request))

        if not is_admin(authenticated):
            messages.error(request, "Access denied. This account does not have the admin role.")
        else:
            request.session["user"] = authenticated
            messages.success(request, f"Welcome back, {authenticated['full_name']} (Admin).")
            return redirect("admin_dashboard")

    return render(request, "store/admin_login.html", base_context(request))


KNOWN_CATEGORIES = ["Shirts", "T-Shirts", "Polo Shirts", "Sweatshirts", "Hoodies", "Jackets",
                    "Blazers", "Pants", "Jeans", "Footwear"]
DEFAULT_IMAGE = "/static/img/product/product-1.jpg"
IMAGE_URL_PREFIXES = ("/static/", "/media/", "/images/", "https://", "http://")


def _category_key(name: str) -> str:
    """'T-Shirts', 't shirt' and 'Tshirts' all give the same key."""
    key = "".join(ch for ch in name.lower() if ch.isalnum())
    return key[:-1] if key.endswith("s") else key


def _canonical_category(raw: str, products: list[dict]) -> tuple[str, bool]:
    """Match a typed category to an existing one; returns (category, is_new)."""
    known = KNOWN_CATEGORIES + [p.get("category", "") for p in products if p.get("category")]
    for name in known:
        if _category_key(name) == _category_key(raw):
            return name, False
    return raw.strip().title(), True


def _product_form_data(request, product_id=None, fallback_image=""):
    """
    Read and check the product form. Returns (data, errors, form) where `form`
    holds what the admin typed, so the form can be shown again after an error.
    """
    post = request.POST
    form = {key: post.get(key, "").strip() for key in
            ("name", "category", "price", "rating", "sizes", "image_url", "description")}
    form["size_list"] = form["sizes"]
    if product_id:
        form["id"] = product_id
    errors = []
    products = firebase_service.list_products()

    name = " ".join(form["name"].split())
    if not name:
        errors.append("Product name is required.")
    elif len(name) > 120:
        errors.append("Product name is too long (120 characters at most).")
    elif any(p.get("id") != product_id and (p.get("name") or "").strip().lower() == name.lower() for p in products):
        errors.append(f"A product named '{name}' already exists.")

    category, new_category = ("", False)
    if not form["category"]:
        errors.append("Category is required.")
    else:
        category, new_category = _canonical_category(form["category"], products)

    price = to_float(form["price"])
    if price is None or not math.isfinite(price) or price <= 0:
        errors.append("Price must be more than ৳0.")
    elif price > 10_000_000:
        errors.append("Price is too high.")

    sizes = [x.strip() for x in form["sizes"].split(",") if x.strip()]
    if len(set(s.lower() for s in sizes)) != len(sizes):
        errors.append("Each size should be listed only once.")
    effective_sizes = sizes or firebase_service.sizes_for({"category": category})
    posted = dict(zip(post.getlist("size_name"), post.getlist("size_qty")))
    size_stock, bad_sizes = {}, []
    for size in effective_sizes:
        raw = (posted.get(size) or "0").strip()
        try:
            qty = int(raw)
        except ValueError:
            qty = -1
        if qty < 0:
            bad_sizes.append(size)
        size_stock[size] = max(qty, 0)
    if bad_sizes:
        errors.append(f"Stock must be a whole number, 0 or more (check size {', '.join(bad_sizes)}).")
    form["size_rows"] = [(size, posted.get(size, "0")) for size in effective_sizes]

    rating = 4.5
    if form["rating"]:
        rating = to_float(form["rating"])
        if rating is None or not 1 <= rating <= 5:
            errors.append("Rating must be between 1 and 5.")

    image_url = form["image_url"] or fallback_image or DEFAULT_IMAGE
    if not image_url.lower().startswith(IMAGE_URL_PREFIXES):
        errors.append("Image URL must start with https://, http://, /static/, /media/ or /images/.")

    data = {
        "name": name,
        "category": category,
        "price": round(price, 2) if price else 0,
        "rating": rating if rating is not None else 4.5,
        "image_url": image_url,
        "description": form["description"],
        "sizes": sizes,
        **firebase_service.stock_fields(size_stock),
    }
    if new_category and not errors:
        messages.info(request, f"New category '{category}' created.")
    return data, errors, form


def _apply_uploaded_image(request, data):
    """An uploaded photo wins over the Image URL field."""
    upload = request.FILES.get("image_file")
    if upload:
        data["image_url"], (width, height) = save_product_image(upload)
        if max(width, height) < SHARP_ZOOM_SIDE:
            messages.warning(
                request,
                f"The photo is only {width}×{height} px, so it will look blurry when customers zoom in. "
                f"For a sharp zoom, upload a photo at least {SHARP_ZOOM_SIDE} px wide.",
            )


def _remove_unused_image(url):
    """Delete an uploaded photo once no product points to it any more."""
    if url and not any(p.get("image_url") == url for p in firebase_service.list_products()):
        delete_product_image(url)


def _dashboard_stats():
    orders = firebase_service.list_orders()
    products = firebase_service.list_products()
    return {
        "low_stock": sum(1 for p in products if to_int(p.get("stock")) <= 5),
        "sizes_out": sum(1 for p in products for qty in firebase_service.size_stock_of(p).values() if qty == 0),
        "pending_payments": sum(1 for o in orders if o.get("payment", {}).get("status") == "Pending Verification"),
        "open_orders": sum(1 for o in orders if o.get("order_status") in ("Pending", "Processing", "Shipped")),
        "order_total": len(orders),
    }


@admin_required
def admin_dashboard(request, edit_product=None, form=None):
    products = sort_products(firebase_service.list_products(), "")
    for p in products:
        p["size_list"] = ", ".join(firebase_service.sizes_for(p))
        p["size_rows"] = list(firebase_service.size_stock_of(p).items())
    categories = sorted({*KNOWN_CATEGORIES, *(p.get("category") for p in products if p.get("category"))})
    category_sizes = {c.lower(): firebase_service.sizes_for({"category": c}) for c in categories}
    category_sizes["__default__"] = [firebase_service.ONE_SIZE]
    return render(request, "store/admin_dashboard.html", base_context(
        request,
        tab="products",
        products=products,
        edit_product=edit_product,
        form=form or edit_product,
        categories=categories,
        category_sizes=category_sizes,
        **_dashboard_stats(),
    ))


@admin_required
@require_POST
def admin_add_product(request):
    data, errors, form = _product_form_data(request)
    if not errors:
        try:
            _apply_uploaded_image(request, data)
        except ImageUploadError as exc:
            errors.append(str(exc))
    if errors:
        for error in errors:
            messages.error(request, error)
        return admin_dashboard(request, form=form)
    firebase_service.create_product(data)
    messages.success(request, f"Added product '{data['name']}'.")
    return redirect("admin_dashboard")


@admin_required
def admin_edit_product(request, product_id):
    product = firebase_service.get_product(product_id)
    if not product:
        messages.error(request, "Product not found.")
        return redirect("admin_dashboard")

    form = None
    if request.method == "POST":
        old_image = product.get("image_url", "")
        data, errors, form = _product_form_data(request, product_id=product_id, fallback_image=old_image)
        if not errors:
            try:
                _apply_uploaded_image(request, data)
            except ImageUploadError as exc:
                errors.append(str(exc))
        if not errors:
            firebase_service.update_product(product_id, data)
            if data["image_url"] != old_image:
                _remove_unused_image(old_image)
            messages.success(request, f"Updated product '{data['name']}'.")
            return redirect("admin_dashboard")
        for error in errors:
            messages.error(request, error)

    product["size_list"] = ", ".join(product.get("sizes") or [])
    product["size_rows"] = list(firebase_service.size_stock_of(product).items())
    return admin_dashboard(request, edit_product=product, form=form)


@admin_required
@require_POST
def admin_delete_product(request, product_id):
    product = firebase_service.get_product(product_id) or {}
    firebase_service.delete_product(product_id)
    _remove_unused_image(product.get("image_url", ""))
    messages.info(request, "Product deleted.")
    return redirect("admin_dashboard")


ORDER_FLOW = ["Pending", "Processing", "Shipped", "Delivered"]


def next_statuses(order: dict) -> list[str]:
    """
    Statuses an order may move to: only forward along ORDER_FLOW, or Cancelled.
    Delivered and Cancelled are final, and an unverified bKash/Nagad payment
    must be verified (which moves the order to Processing) before shipping.
    """
    current = order.get("order_status", "Pending")
    if current not in ORDER_FLOW or current == "Delivered":
        return []
    if order.get("payment", {}).get("status") in ("Pending Verification", "Rejected"):
        return ["Cancelled"]
    return ORDER_FLOW[ORDER_FLOW.index(current) + 1:] + ["Cancelled"]


def _status_refusal(order: dict, new_status: str) -> str:
    current = order.get("order_status")
    if current in ("Delivered", "Cancelled"):
        return f"A {current.lower()} order cannot be changed."
    if order.get("payment", {}).get("status") == "Pending Verification":
        return "Verify the payment first. Unpaid bKash/Nagad orders can only be cancelled."
    if new_status in ORDER_FLOW:
        return f"An order cannot go back from {current} to {new_status}."
    return "Invalid status."


@admin_required
def admin_orders(request):
    status = request.GET.get("status", "")
    payment = request.GET.get("payment", "")
    orders = firebase_service.list_orders(status=status)
    if payment:
        orders = [o for o in orders if o.get("payment", {}).get("status") == payment]
    return render(request, "store/admin_orders.html", base_context(
        request,
        tab="orders",
        orders=orders,
        status_filter=status,
        payment_filter=payment,
        order_statuses=firebase_service.ORDER_STATUSES,
        payment_statuses=firebase_service.PAYMENT_STATUSES,
        **_dashboard_stats(),
    ))


@admin_required
def admin_order_detail(request, order_id):
    order = firebase_service.get_order(order_id)
    if not order:
        messages.error(request, "Order not found.")
        return redirect("admin_orders")

    if request.method == "POST":
        action = request.POST.get("action")
        payment_status = order.get("payment", {}).get("status")
        awaiting_payment = payment_status == "Pending Verification" and order.get("order_status") != "Cancelled"
        if action in ("verify_payment", "reject_payment") and not awaiting_payment:
            messages.error(request, "This payment can no longer be verified or rejected.")
        elif action == "verify_payment":
            firebase_service.update_order(order_id, {"payment": {"status": "Verified"}, "order_status": "Processing"})
            messages.success(request, f"Payment for {order_id} verified. Order moved to Processing.")
        elif action == "reject_payment":
            firebase_service.update_order(order_id, {"payment": {"status": "Rejected"}, "order_status": "Cancelled"})
            messages.info(request, f"Payment rejected. Order {order_id} cancelled and stock restored.")
        elif action == "set_status":
            new_status = request.POST.get("order_status", "")
            allowed = next_statuses(order)
            if new_status == order.get("order_status"):
                messages.info(request, "The order already has that status.")
            elif new_status not in allowed:
                messages.error(request, _status_refusal(order, new_status))
            else:
                changes = {"order_status": new_status}
                if new_status == "Delivered" and payment_status == "Cash on Delivery":
                    changes["payment"] = {"status": "Paid"}
                firebase_service.update_order(order_id, changes)
                messages.success(request, f"Order {order_id} marked as {new_status}.")
        return redirect("admin_order_detail", order_id=order_id)

    return render(request, "store/admin_order_detail.html", base_context(
        request,
        tab="orders",
        order=order,
        next_statuses=next_statuses(order),
        awaiting_payment=order.get("payment", {}).get("status") == "Pending Verification"
        and order.get("order_status") != "Cancelled",
    ))
