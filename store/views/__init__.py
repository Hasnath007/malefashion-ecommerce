"""
Views are split by module so each project requirement lives in its own file:

- accounts.py : User Accounts (register, login, forgotten password, profile, password)
- catalog.py  : Product Catalog (browse, search, filter, sort, details)
- cart.py     : Shopping Cart
- outfit.py   : Outfit Builder / Mix & Match Studio
- checkout.py : Checkout & Payment, My Orders
- admin.py    : Admin/Seller product, stock and order management
"""
from .accounts import (forgot_password_view, login_view, logout_view, password_change, profile_update,
                       profile_view, register_view, reset_password_view)
from .admin import (admin_add_product, admin_dashboard, admin_delete_product, admin_edit_product,
                    admin_login_view, admin_order_detail, admin_orders)
from .cart import cart_add, cart_remove, cart_update, cart_view
from .catalog import catalog, home, newsletter_subscribe, product_detail, product_image
from .checkout import checkout_view, order_detail, orders_list, payment_view
from .outfit import outfit_add, outfit_builder, outfit_cutout
