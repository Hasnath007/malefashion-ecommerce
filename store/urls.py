from django.urls import path

from . import views

urlpatterns = [
    # Product Catalog
    path("", views.home, name="home"),
    path("catalog/", views.catalog, name="catalog"),
    path("product/<str:product_id>/", views.product_detail, name="product_detail"),
    path("images/<str:image_id>.<str:ext>", views.product_image, name="product_image"),
    path("newsletter/", views.newsletter_subscribe, name="newsletter_subscribe"),

    # User Accounts
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("forgot-password/", views.forgot_password_view, name="forgot_password"),
    path("reset-password/", views.reset_password_view, name="reset_password"),
    path("profile/", views.profile_view, name="profile"),
    path("profile/update/", views.profile_update, name="profile_update"),
    path("profile/password/", views.password_change, name="password_change"),

    # Shopping Cart
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<str:product_id>/", views.cart_add, name="cart_add"),
    path("cart/update/<str:item_key>/", views.cart_update, name="cart_update"),
    path("cart/remove/<str:item_key>/", views.cart_remove, name="cart_remove"),

    # Outfit Builder / Mix & Match Studio
    path("outfit/", views.outfit_builder, name="outfit"),
    path("outfit/add/", views.outfit_add, name="outfit_add"),
    path("outfit/cutout/<str:product_id>.webp", views.outfit_cutout, name="outfit_cutout"),

    # Checkout & Payment
    path("checkout/", views.checkout_view, name="checkout"),
    path("checkout/payment/", views.payment_view, name="checkout_payment"),
    path("orders/", views.orders_list, name="orders"),
    path("orders/<str:order_id>/", views.order_detail, name="order_detail"),

    # Admin / Seller panel
    path("admin-login/", views.admin_login_view, name="admin_login"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-dashboard/add/", views.admin_add_product, name="admin_add_product"),
    path("admin-dashboard/edit/<str:product_id>/", views.admin_edit_product, name="admin_edit_product"),
    path("admin-dashboard/delete/<str:product_id>/", views.admin_delete_product, name="admin_delete_product"),
    path("admin-dashboard/orders/", views.admin_orders, name="admin_orders"),
    path("admin-dashboard/orders/<str:order_id>/", views.admin_order_detail, name="admin_order_detail"),
]
