from django.contrib import messages
from django.shortcuts import redirect, render
from . import firebase_service


def _current_user(request):
    return request.session.get("user")


def home(request):
    products = firebase_service.list_products()[:4]
    return render(request, "store/home.html", {
        "user_profile": _current_user(request),
        "featured_products": products,
        "firebase_connected": firebase_service.is_firebase_connected(),
    })


def catalog(request):
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    max_price_raw = request.GET.get("max_price", "").strip()
    min_rating_raw = request.GET.get("min_rating", "").strip()

    max_price = float(max_price_raw) if max_price_raw else None
    min_rating = float(min_rating_raw) if min_rating_raw else None

    products = firebase_service.list_products(
        search=search,
        category=category,
        max_price=max_price,
        min_rating=min_rating,
    )
    categories = firebase_service.list_categories()

    return render(request, "store/catalog.html", {
        "user_profile": _current_user(request),
        "products": products,
        "categories": categories,
        "search": search,
        "selected_category": category,
        "max_price": max_price_raw,
        "min_rating": min_rating_raw,
        "firebase_connected": firebase_service.is_firebase_connected(),
    })


def register_view(request):
    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        role = request.POST.get("role", "customer")

        if not full_name or not email or len(password) < 6:
            messages.error(request, "Please fill all fields. Password must be at least 6 characters.")
            return render(request, "store/register.html", {"user_profile": _current_user(request)})

        user_profile, error = firebase_service.register_user(full_name, email, password, role)
        if error:
            messages.error(request, error)
            return render(request, "store/register.html", {"user_profile": _current_user(request)})

        request.session["user"] = user_profile
        messages.success(request, f"Welcome, {user_profile['full_name']}! Your account is ready.")
        return redirect("profile")

    return render(request, "store/register.html", {"user_profile": _current_user(request)})


def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        password = request.POST.get("password", "")
        user_profile = firebase_service.authenticate_user(email, password)
        if not user_profile:
            messages.error(request, "Invalid email or password.")
            return render(request, "store/login.html", {"user_profile": _current_user(request)})

        request.session["user"] = user_profile
        messages.success(request, f"Signed in as {user_profile['full_name']}.")
        return redirect("profile")

    return render(request, "store/login.html", {"user_profile": _current_user(request)})


def logout_view(request):
    request.session.pop("user", None)
    messages.info(request, "You have been logged out.")
    return redirect("home")


def profile_view(request):
    user_profile = _current_user(request)
    if not user_profile:
        messages.info(request, "Please log in to view your profile.")
        return redirect("login")

    return render(request, "store/profile.html", {
        "user_profile": user_profile,
        "firebase_connected": firebase_service.is_firebase_connected(),
    })
