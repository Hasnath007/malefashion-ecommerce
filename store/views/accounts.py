"""User Accounts: register, login, logout, forgotten password, profile, address and password."""
import time

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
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


RESET_EMAIL_COOLDOWN = 60  # seconds between reset emails from one browser


def forgot_password_view(request):
    """Step 1 of a password reset: Firebase emails the customer a one-time link."""
    sent_to = request.session.get("reset_sent_to", "")
    email = request.POST.get("email", "").strip().lower() if request.method == "POST" else sent_to

    if request.method == "POST":
        wait = RESET_EMAIL_COOLDOWN - int(time.time() - request.session.get("reset_sent_at", 0))
        if wait > 0:
            messages.error(request, f"Please wait {wait} seconds before requesting another email.")
        else:
            try:
                auth_service.send_password_reset(email, request.build_absolute_uri(reverse("reset_password")))
            except auth_service.AuthError as exc:
                messages.error(request, str(exc))
            else:
                request.session["reset_sent_to"] = email
                request.session["reset_sent_at"] = time.time()
                return redirect("forgot_password")

    return render(request, "store/forgot_password.html", base_context(request, email=email, sent_to=sent_to))


def reset_password_view(request):
    """
    Step 2: the link in the email opens this page (?mode=resetPassword&oobCode=...).
    It works when Firebase's email template "action URL" points to /reset-password/.
    """
    oob_code = request.POST.get("oobCode") or request.GET.get("oobCode", "")
    mode = request.GET.get("mode", "resetPassword")
    ctx = {"oob_code": oob_code}

    if request.method == "GET" and mode != "resetPassword":
        ctx["link_error"] = "This link is not a password reset link."
        return render(request, "store/reset_password.html", base_context(request, **ctx))

    try:
        ctx["account_email"] = auth_service.check_reset_code(oob_code)
    except auth_service.AuthError as exc:
        ctx["link_error"] = str(exc)
        return render(request, "store/reset_password.html", base_context(request, **ctx))

    if request.method == "POST":
        new_password = request.POST.get("new_password", "")
        if new_password != request.POST.get("confirm_password", ""):
            messages.error(request, "The two passwords do not match.")
        else:
            try:
                email = auth_service.reset_password(oob_code, new_password)
            except auth_service.AuthError as exc:
                messages.error(request, str(exc))
            else:
                for key in ("user", "reset_sent_to", "reset_sent_at"):
                    request.session.pop(key, None)
                messages.success(request, f"Your password has been changed. Sign in as {email} with your new password.")
                return redirect("login")

    return render(request, "store/reset_password.html", base_context(request, **ctx))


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
