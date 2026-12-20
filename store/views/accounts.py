"""User Accounts: register, login, logout, profile, address and password."""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .. import auth_service, firebase_service
from ._common import base_context, current_user, is_admin, is_safe_url, login_required
from .cart import merge_guest_cart
from .checkout import DIVISIONS, clean_phone


def _redirect_after_login(request, default="profile"):
    nxt = request.POST.get("next") or request.GET.get("next")
    return redirect(nxt if is_safe_url(request, nxt) else default)


def register_view(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")

        try:
            # Public registration always creates a Customer account.
            user_profile = auth_service.register(full_name, email, password)
        except auth_service.AuthError as exc:
            messages.error(request, str(exc))
            return render(request, "store/register.html", base_context(request, next=request.POST.get("next", "")))

        request.session["user"] = user_profile
        merge_guest_cart(request, user_profile["email"])
        messages.success(request, f"Welcome, {user_profile['full_name']}! Your account is ready.")
        return _redirect_after_login(request)

    return render(request, "store/register.html", base_context(request, next=request.GET.get("next", "")))


def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        try:
            user_profile = auth_service.sign_in(email, password)
        except auth_service.AuthError as exc:
            messages.error(request, str(exc))
            return render(request, "store/login.html", base_context(request, next=request.POST.get("next", "")))

        request.session["user"] = user_profile
        merge_guest_cart(request, user_profile["email"])
        messages.success(request, f"Signed in as {user_profile['full_name']}.")
        return _redirect_after_login(request)

    return render(request, "store/login.html", base_context(request, next=request.GET.get("next", "")))


def logout_view(request):
    for key in ("user", "checkout_shipping"):
        request.session.pop(key, None)
    messages.info(request, "You have been logged out.")
    return redirect("home")


@login_required
def profile_view(request):
    stored = firebase_service.get_user(current_user(request)["email"]) or {}
    orders = firebase_service.list_orders(user_email=current_user(request)["email"])
    return render(request, "store/profile.html", base_context(
        request,
        address=stored.get("address", {}),
        phone=stored.get("phone", ""),
        divisions=DIVISIONS,
        order_count=len(orders),
        is_admin_user=is_admin(current_user(request)),
    ))


@login_required
@require_POST
def profile_update(request):
    user = current_user(request)
    full_name = request.POST.get("full_name", "").strip()
    phone_raw = request.POST.get("phone", "").strip()
    phone = clean_phone(phone_raw) if phone_raw else ""

    if not full_name:
        messages.error(request, "Full name cannot be empty.")
        return redirect("profile")
    if phone_raw and not phone:
        messages.error(request, "Enter a valid Bangladeshi mobile number (01XXXXXXXXX).")
        return redirect("profile")

    address = {
        "division": request.POST.get("division", "").strip(),
        "district": request.POST.get("district", "").strip(),
        "area": request.POST.get("area", "").strip(),
        "address": request.POST.get("address", "").strip(),
    }
    firebase_service.update_user(user["email"], {"full_name": full_name, "phone": phone, "address": address})
    request.session["user"] = {**user, "full_name": full_name}
    messages.success(request, "Profile updated.")
    return redirect("profile")


@login_required
@require_POST
def password_change(request):
    current = request.POST.get("current_password", "")
    new = request.POST.get("new_password", "")
    confirm = request.POST.get("confirm_password", "")
    if new != confirm:
        messages.error(request, "New passwords do not match.")
    else:
        try:
            auth_service.change_password(current_user(request)["email"], current, new)
            messages.success(request, "Password changed successfully.")
        except auth_service.AuthError as exc:
            messages.error(request, str(exc))
    return redirect("profile")
