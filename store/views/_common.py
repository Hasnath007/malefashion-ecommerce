"""Small helpers shared by all view modules."""
from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from .. import firebase_service


def current_user(request):
    return request.session.get("user")


def user_email(request):
    user = current_user(request)
    return user.get("email") if user else None


def is_admin(user_profile) -> bool:
    return bool(user_profile and user_profile.get("role", "").lower() in ("admin", "seller"))


def to_float(raw):
    try:
        return float(raw) if raw not in (None, "") else None
    except (TypeError, ValueError):
        return None


def to_int(raw, default=0):
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return default


def stock_of(product, size: str | None = None) -> int:
    """Total stock, or the stock of one size."""
    if not product:
        return 0
    if size is None:
        return max(to_int(product.get("stock", 0)), 0)
    return firebase_service.size_stock_of(product).get(size, 0)


def is_safe_url(request, url) -> bool:
    return bool(url) and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()})


def safe_back(request, fallback="catalog"):
    referer = request.META.get("HTTP_REFERER")
    return redirect(referer if is_safe_url(request, referer) else fallback)


def login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not current_user(request):
            messages.info(request, "Please sign in to continue.")
            return redirect(f"{reverse('login')}?next={request.get_full_path()}")
        return view(request, *args, **kwargs)
    return wrapper


def _refresh_role(request, user):
    """
    Re-read the role from Firestore so that removing someone's admin role
    takes effect at once, not only after they sign out.
    """
    if not user or not firebase_service.is_firebase_connected():
        return user
    profile = firebase_service.get_user(user.get("email", ""))
    role = (profile or {}).get("role", "customer")
    if role != user.get("role"):
        user = {**user, "role": role}
        request.session["user"] = user
    return user


def admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = _refresh_role(request, current_user(request))
        if not is_admin(user):
            messages.error(request, "Admin access required.")
            return redirect("admin_login" if not user else "home")
        return view(request, *args, **kwargs)
    return wrapper


def base_context(request, **extra):
    return {
        "user_profile": current_user(request),
        "firebase_connected": firebase_service.is_firebase_connected(),
        **extra,
    }
