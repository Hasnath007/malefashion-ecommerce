"""Checkout & Payment: shipping address -> payment (bKash / Nagad / COD) -> order."""
import re

from django.conf import settings
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse

from .. import firebase_service
from ._common import base_context, current_user, is_admin, login_required

DIVISIONS = ["Dhaka", "Chattogram", "Rajshahi", "Khulna", "Barishal", "Sylhet", "Rangpur", "Mymensingh"]

PAYMENT_METHODS = {
    "bkash": "bKash",
    "nagad": "Nagad",
    "cod": "Cash on Delivery",
}

TRX_ID_PATTERN = re.compile(r"^[A-Z0-9]{8,12}$")


def clean_phone(raw: str) -> str:
    """Normalise a Bangladeshi mobile number to 01XXXXXXXXX, or return '' if invalid."""
    digits = re.sub(r"[\s\-()]", "", raw or "")
    if digits.startswith("+88"):
        digits = digits[3:]
    elif digits.startswith("88") and len(digits) == 13:
        digits = digits[2:]
    return digits if re.fullmatch(r"01[3-9]\d{8}", digits) else ""


def delivery_fee_for(district: str) -> int:
    if district.strip().lower() == "dhaka":
        return settings.DELIVERY_FEE_INSIDE_DHAKA
    return settings.DELIVERY_FEE_OUTSIDE_DHAKA


def _cart_or_redirect(request):
    from .cart import load_cart, refresh_cart  # local import avoids a cycle with accounts

    cart = load_cart(request)
    items, subtotal = refresh_cart(request, cart)
    return items, subtotal


def _summary(items, subtotal, shipping=None):
    fee = delivery_fee_for(shipping.get("district", "")) if shipping else None
    return {
        "cart_items": items,
        "cart_subtotal": subtotal,
        "delivery_fee": fee,
        "grand_total": subtotal + (fee or 0),
    }


@login_required
def checkout_view(request):
    items, subtotal = _cart_or_redirect(request)
    if not items:
        messages.info(request, "Your cart is empty.")
        return redirect("cart")

    user = current_user(request)
    stored = firebase_service.get_user(user["email"]) or {}
    saved_address = stored.get("address") or {}
    form = request.session.get("checkout_shipping") or {
        "full_name": user.get("full_name", ""),
        "phone": stored.get("phone", ""),
        **saved_address,
    }
    errors = {}

    if request.method == "POST":
        form = {k: request.POST.get(k, "").strip() for k in
                ("full_name", "phone", "division", "district", "area", "address", "note")}
        phone = clean_phone(form["phone"])
        if not form["full_name"]:
            errors["full_name"] = "Enter the receiver's name."
        if not phone:
            errors["phone"] = "Enter a valid Bangladeshi mobile number (01XXXXXXXXX)."
        if form["division"] not in DIVISIONS:
            errors["division"] = "Choose a division."
        if not form["district"]:
            errors["district"] = "Enter the district."
        if not form["area"]:
            errors["area"] = "Enter the area / thana."
        if len(form["address"]) < 8:
            errors["address"] = "Enter the full address (house, road, etc.)."

        if not errors:
            form["phone"] = phone
            request.session["checkout_shipping"] = form
            if request.POST.get("save_address"):
                firebase_service.update_user(user["email"], {
                    "phone": phone,
                    "address": {k: form[k] for k in ("division", "district", "area", "address")},
                })
            return redirect("checkout_payment")
        messages.error(request, "Please fix the highlighted fields.")

    return render(request, "store/checkout.html", base_context(
        request,
        form=form,
        errors=errors,
        divisions=DIVISIONS,
        step=1,
        inside_fee=settings.DELIVERY_FEE_INSIDE_DHAKA,
        outside_fee=settings.DELIVERY_FEE_OUTSIDE_DHAKA,
        **_summary(items, subtotal, form if form.get("district") else None),
    ))


@login_required
def payment_view(request):
    shipping = request.session.get("checkout_shipping")
    if not shipping:
        return redirect("checkout")
    items, subtotal = _cart_or_redirect(request)
    if not items:
        messages.info(request, "Your cart is empty.")
        return redirect("cart")

    summary = _summary(items, subtotal, shipping)
    form = {"method": "bkash", "sender_number": "", "trx_id": ""}
    errors = {}

    if request.method == "POST":
        form = {
            "method": request.POST.get("method", ""),
            "sender_number": request.POST.get("sender_number", "").strip(),
            "trx_id": request.POST.get("trx_id", "").strip().upper(),
        }
        method = form["method"]
        if method not in PAYMENT_METHODS:
            errors["method"] = "Choose a payment method."
        elif method in ("bkash", "nagad"):
            sender = clean_phone(form["sender_number"])
            if not sender:
                errors["sender_number"] = f"Enter the {PAYMENT_METHODS[method]} number you sent money from."
            if not TRX_ID_PATTERN.match(form["trx_id"]):
                errors["trx_id"] = "Transaction ID must be 8-12 letters/numbers (from your payment SMS)."
            elif firebase_service.trx_id_used(form["trx_id"]):
                errors["trx_id"] = "This Transaction ID has already been used for another order."

        if not errors:
            user = current_user(request)
            if method == "cod":
                payment = {"method": "cod", "method_label": PAYMENT_METHODS["cod"], "status": "Cash on Delivery"}
            else:
                payment = {
                    "method": method,
                    "method_label": PAYMENT_METHODS[method],
                    "sender_number": clean_phone(form["sender_number"]),
                    "trx_id": form["trx_id"],
                    "status": "Pending Verification",
                }
            order = {
                "user_email": user["email"],
                "user_name": user.get("full_name", ""),
                "items": [{
                    "product_id": i["product_id"],
                    "name": i["name"],
                    "size": i["size"],
                    "price": i["price"],
                    "quantity": i["quantity"],
                    "image_url": i["image_url"],
                    "line_total": i["line_total"],
                } for i in items],
                "shipping": shipping,
                "subtotal": summary["cart_subtotal"],
                "delivery_fee": summary["delivery_fee"],
                "total": summary["grand_total"],
                "payment": payment,
                "order_status": "Pending",
            }
            try:
                order_id = firebase_service.place_order(order)
            except firebase_service.OrderError as exc:
                messages.error(request, str(exc))
                return redirect("cart")

            firebase_service.save_cart(user["email"], request.session, {})
            request.session.pop("checkout_shipping", None)
            messages.success(request, f"Order {order_id} placed successfully!")
            return redirect(reverse("order_detail", args=[order_id]) + "?placed=1")
        messages.error(request, "Please fix the payment details.")

    return render(request, "store/payment.html", base_context(
        request,
        shipping=shipping,
        form=form,
        errors=errors,
        step=2,
        bkash_number=settings.STORE_BKASH_NUMBER,
        nagad_number=settings.STORE_NAGAD_NUMBER,
        demo_mode=settings.PAYMENT_DEMO_MODE,
        **summary,
    ))


@login_required
def orders_list(request):
    orders = firebase_service.list_orders(user_email=current_user(request)["email"])
    return render(request, "store/orders.html", base_context(request, orders=orders))


@login_required
def order_detail(request, order_id):
    order = firebase_service.get_order(order_id)
    user = current_user(request)
    if not order or (order.get("user_email") != user["email"] and not is_admin(user)):
        raise Http404("Order not found")
    steps = ["Pending", "Processing", "Shipped", "Delivered"]
    status = order.get("order_status", "Pending")
    return render(request, "store/order_detail.html", base_context(
        request,
        order=order,
        just_placed=request.GET.get("placed") == "1",
        steps=steps,
        order_step=steps.index(status) if status in steps else -1,
    ))
