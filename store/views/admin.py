"""Admin / Seller panel: products, stock, and order + payment management."""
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


def _product_form_data(request, fallback_image=""):
    sizes = [s.strip() for s in request.POST.get("sizes", "").split(",") if s.strip()]
    return {
        "name": request.POST.get("name", "").strip(),
        "category": request.POST.get("category", "").strip(),
        "price": max(to_float(request.POST.get("price")) or 0, 0),
        "stock": max(to_int(request.POST.get("stock")), 0),
        "rating": min(max(to_float(request.POST.get("rating")) or 4.5, 1), 5),
        "image_url": request.POST.get("image_url", "").strip() or fallback_image or "/static/img/product/product-1.jpg",
        "description": request.POST.get("description", "").strip(),
        "sizes": sizes,
    }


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
        "pending_payments": sum(1 for o in orders if o.get("payment", {}).get("status") == "Pending Verification"),
        "open_orders": sum(1 for o in orders if o.get("order_status") in ("Pending", "Processing", "Shipped")),
        "order_total": len(orders),
    }


@admin_required
def admin_dashboard(request, edit_product=None):
    products = sort_products(firebase_service.list_products(), "")
    for p in products:
        p["size_list"] = ", ".join(firebase_service.sizes_for(p))
    return render(request, "store/admin_dashboard.html", base_context(
        request,
        tab="products",
        products=products,
        edit_product=edit_product,
        **_dashboard_stats(),
    ))


@admin_required
@require_POST
def admin_add_product(request):
    data = _product_form_data(request)
    if not data["name"] or not data["category"]:
        messages.error(request, "Product name and category are required.")
        return redirect("admin_dashboard")
    try:
        _apply_uploaded_image(request, data)
    except ImageUploadError as exc:
        messages.error(request, str(exc))
        return redirect("admin_dashboard")
    firebase_service.create_product(data)
    messages.success(request, f"Added product '{data['name']}'.")
    return redirect("admin_dashboard")


@admin_required
def admin_edit_product(request, product_id):
    product = firebase_service.get_product(product_id)
    if not product:
        messages.error(request, "Product not found.")
        return redirect("admin_dashboard")

    if request.method == "POST":
        old_image = product.get("image_url", "")
        data = _product_form_data(request, fallback_image=old_image)
        if not data["name"] or not data["category"]:
            messages.error(request, "Product name and category are required.")
        else:
            try:
                _apply_uploaded_image(request, data)
            except ImageUploadError as exc:
                messages.error(request, str(exc))
            else:
                firebase_service.update_product(product_id, data)
                if data["image_url"] != old_image:
                    _remove_unused_image(old_image)
                messages.success(request, f"Updated product '{data['name']}'.")
                return redirect("admin_dashboard")

    product["size_list"] = ", ".join(product.get("sizes") or [])
    return admin_dashboard(request, edit_product=product)


@admin_required
@require_POST
def admin_delete_product(request, product_id):
    product = firebase_service.get_product(product_id) or {}
    firebase_service.delete_product(product_id)
    _remove_unused_image(product.get("image_url", ""))
    messages.info(request, "Product deleted.")
    return redirect("admin_dashboard")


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
        if action == "verify_payment" and payment_status == "Pending Verification":
            firebase_service.update_order(order_id, {"payment": {"status": "Verified"}, "order_status": "Processing"})
            messages.success(request, f"Payment for {order_id} verified. Order moved to Processing.")
        elif action == "reject_payment" and payment_status == "Pending Verification":
            firebase_service.update_order(order_id, {"payment": {"status": "Rejected"}, "order_status": "Cancelled"})
            messages.info(request, f"Payment rejected. Order {order_id} cancelled and stock restored.")
        elif action == "set_status":
            new_status = request.POST.get("order_status", "")
            if new_status not in firebase_service.ORDER_STATUSES:
                messages.error(request, "Invalid status.")
            elif order.get("order_status") == "Cancelled":
                messages.error(request, "A cancelled order cannot be changed.")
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
        order_statuses=firebase_service.ORDER_STATUSES,
    ))
