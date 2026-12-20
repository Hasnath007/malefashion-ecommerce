from . import firebase_service


def cart_summary(request):
    user_profile = request.session.get("user")
    user_email = user_profile.get("email") if user_profile else None
    cart_dict = firebase_service.get_cart(user_email, request.session.get("cart", {}))

    count = sum(int(item.get("quantity", 0)) for item in cart_dict.values())
    total = sum(float(item.get("price", 0)) * int(item.get("quantity", 0)) for item in cart_dict.values())

    return {
        "cart_count": count,
        "cart_total": total,
    }
