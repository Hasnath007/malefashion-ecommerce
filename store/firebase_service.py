"""
Firestore data access: user profiles, products, carts, orders and newsletter.
(Sign-in and passwords are handled by auth_service.py with Firebase Authentication.)

When FIREBASE_CREDENTIALS_PATH points to a valid Firebase service account JSON,
this module reads and writes directly to Cloud Firestore. Otherwise, it falls
back to local in-memory sample data so the site can be tested immediately.
"""
import copy
import time
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import logging
from pathlib import Path
from django.conf import settings
from google.cloud.firestore_v1.base_query import FieldFilter

_firestore_client = None
_firebase_initialized = False

# Sample clothing catalog used when Firebase credentials are not yet configured.
# Men's clothing & footwear catalog (images from the MaleFashion theme).
SAMPLE_PRODUCTS = [
    {"id": "p2", "name": "Camel Utility Overshirt", "category": "Shirts", "price": 2650, "rating": 4.6, "stock": 50,
     "description": "Heavy cotton twill overshirt with twin flap chest pockets. Wear it open over a tee or buttoned as a shirt.",
     "image_url": "/static/img/product/product-2.jpg"},
    {"id": "p5", "name": "Graphic Print T-Shirt", "category": "T-Shirts", "price": 950, "rating": 4.7, "stock": 30,
     "description": "Black cotton crew-neck tee with an abstract white chest print. Regular fit.",
     "image_url": "/static/img/product/product-5.jpg"},
    {"id": "p9", "name": "Floral Sleeve T-Shirt", "category": "T-Shirts", "price": 1150, "rating": 4.7, "stock": 22,
     "description": "Black oversized tee with a tropical floral print across one shoulder.",
     "image_url": "/static/img/product/product-9.jpg"},
    {"id": "p8", "name": "Tipped Polo Shirt", "category": "Polo Shirts", "price": 1450, "rating": 4.5, "stock": 30,
     "description": "Navy pique polo with contrast tipping on the collar and sleeves.",
     "image_url": "/static/img/product/product-8.jpg"},
    {"id": "p15", "name": "Oversized Crew Neck Sweatshirt", "category": "Sweatshirts", "price": 2200, "rating": 4.7, "stock": 26,
     "description": "Soft brushed-fleece sweatshirt in camel with a dropped shoulder and ribbed hem.",
     "image_url": "/static/img/product/product-15.jpg"},
    {"id": "p16", "name": "White Slim-Fit Chinos", "category": "Pants", "price": 2400, "rating": 4.6, "stock": 30,
     "description": "Stretch-cotton chinos with a slim tapered leg. Pairs with sneakers or leather shoes.",
     "image_url": "/static/img/product/product-16.jpg"},
    {"id": "p4", "name": "Suede Hooded Jacket", "category": "Jackets", "price": 5400, "rating": 4.9, "stock": 12,
     "description": "Soft brown faux-suede jacket with a relaxed hood and snap front.",
     "image_url": "/static/img/product/product-4.jpg"},
    {"id": "p17", "name": "Contrast Sleeve Bomber Jacket", "category": "Jackets", "price": 4900, "rating": 4.8, "stock": 14,
     "description": "Black bomber with grey jersey sleeves, ribbed cuffs and zip pockets.",
     "image_url": "/static/img/product/product-17.jpg"},
    {"id": "p12", "name": "Camo Hooded Anorak", "category": "Jackets", "price": 4600, "rating": 4.5, "stock": 9,
     "description": "Lightweight camouflage anorak with a drawcord hem and hood.",
     "image_url": "/static/img/product/product-12.jpg"},
    {"id": "p1", "name": "Retro Runner Sneakers", "category": "Footwear", "price": 4200, "rating": 4.8, "stock": 24,
     "description": "Navy suede-panel runners with a cushioned gum sole for all-day comfort.",
     "image_url": "/static/img/product/product-1.jpg"},
    {"id": "p3", "name": "Leather Low-Top Sneakers", "category": "Footwear", "price": 3800, "rating": 4.5, "stock": 18,
     "description": "Minimal black leather sneakers on a clean white sole.",
     "image_url": "/static/img/product/product-3.jpg"},
    {"id": "p18", "name": "Two-Tone Canvas Sneakers", "category": "Footwear", "price": 3300, "rating": 4.5, "stock": 20,
     "description": "Navy canvas low-tops with a tan suede heel tab and white rubber sole.",
     "image_url": "/static/img/product/product-18.jpg"},
]

logger = logging.getLogger(__name__)
_LOCAL_USERS = {}


def get_firestore():
    global _firestore_client, _firebase_initialized
    if _firebase_initialized:
        return _firestore_client

    _firebase_initialized = True
    cred_path = getattr(settings, "FIREBASE_CREDENTIALS_PATH", "")
    if not cred_path:
        logger.warning("Firebase not connected: FIREBASE_CREDENTIALS_PATH is not set (using sample data).")
        return None

    full_path = Path(cred_path)
    if not full_path.is_absolute():
        full_path = Path(settings.BASE_DIR) / cred_path

    if not full_path.exists():
        logger.warning("Firebase not connected: key file %s was not found (using sample data).", full_path)
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            cred = credentials.Certificate(str(full_path))
            firebase_admin.initialize_app(cred)
        _firestore_client = firestore.client()
    except Exception as error:
        logger.error("Firebase not connected: the key file %s could not be used: %s", full_path, error)
        _firestore_client = None

    return _firestore_client


# Every page lists the products, so the list is kept for a few seconds instead of
# being read from Firestore each time. Stock is always checked live when it matters
# (product page, cart and order), and any change made here clears the list at once.
PRODUCT_LIST_SECONDS = 20
_product_list = {"until": 0.0, "products": []}


def _all_products() -> list[dict]:
    db = get_firestore()
    if db is None:
        return [dict(p) for p in SAMPLE_PRODUCTS]
    if time.monotonic() >= _product_list["until"]:
        _product_list["products"] = [{"id": d.id, **d.to_dict()} for d in db.collection("products").stream()]
        _product_list["until"] = time.monotonic() + PRODUCT_LIST_SECONDS
    return copy.deepcopy(_product_list["products"])


def _products_changed():
    _product_list["until"] = 0.0


def list_products(search="", category="", max_price=None, min_rating=None, include_hidden=False):
    """Products on sale. `include_hidden` adds the ones the admin took off the shop front."""
    products = [p for p in _all_products() if include_hidden or not p.get("hidden")]

    if search:
        q = search.lower()
        products = [
            p for p in products
            if q in p.get("name", "").lower() or q in p.get("description", "").lower()
        ]
    if category:
        products = [p for p in products if p.get("category", "").lower() == category.lower()]
    if max_price is not None:
        products = [p for p in products if float(p.get("price", 0)) <= max_price]
    if min_rating is not None:
        products = [p for p in products if float(p.get("rating", 0)) >= min_rating]

    return products


def list_categories():
    products = list_products()
    return sorted({p.get("category", "Other") for p in products if p.get("category")})


def is_firebase_connected() -> bool:
    return get_firestore() is not None


def get_product(product_id: str):
    db = get_firestore()
    if db is not None:
        doc = db.collection("products").document(product_id).get()
        if doc.exists:
            return {"id": doc.id, **doc.to_dict()}
        return None
    for p in SAMPLE_PRODUCTS:
        if p.get("id") == product_id:
            return dict(p)
    return None


def get_cart(user_email: str | None, session_cart: dict | None = None) -> dict:
    """Fetch per-user cart from Firestore if logged in, else from session."""
    if user_email:
        db = get_firestore()
        if db is not None:
            doc = db.collection("carts").document(user_email.strip().lower()).get()
            if doc.exists:
                return doc.to_dict().get("items", {})
            return {}
    return dict(session_cart or {})


def save_cart(user_email: str | None, request_session, cart_dict: dict):
    """Persist per-user cart to Firestore if logged in, else to session."""
    if user_email:
        db = get_firestore()
        if db is not None:
            db.collection("carts").document(user_email.strip().lower()).set({"items": cart_dict})
            return
    request_session["cart"] = cart_dict
    request_session.modified = True


def create_product(data: dict) -> str:
    db = get_firestore()
    if db is not None:
        _, doc_ref = db.collection("products").add(data)
        _products_changed()
        return doc_ref.id
    new_id = f"p{len(SAMPLE_PRODUCTS) + 1}"
    SAMPLE_PRODUCTS.append({"id": new_id, **data})
    return new_id


def update_product(product_id: str, data: dict):
    db = get_firestore()
    if db is not None:
        from google.api_core.exceptions import NotFound

        ref = db.collection("products").document(product_id)
        try:
            ref.update(data)  # replaces each given field whole (e.g. the size_stock map)
        except NotFound:
            ref.set(data, merge=True)
        _products_changed()
        return
    for p in SAMPLE_PRODUCTS:
        if p.get("id") == product_id:
            p.update(data)
            return


def delete_product(product_id: str):
    db = get_firestore()
    if db is not None:
        db.collection("products").document(product_id).delete()
        _products_changed()
        return
    for i, p in enumerate(SAMPLE_PRODUCTS):
        if p.get("id") == product_id:
            SAMPLE_PRODUCTS.pop(i)
            return


# ---------------------------------------------------------------------------
# Sizes
# ---------------------------------------------------------------------------
CLOTHING_SIZES = ["S", "M", "L", "XL", "XXL"]
FOOTWEAR_SIZES = ["39", "40", "41", "42", "43", "44"]
PANTS_SIZES = ["30", "32", "34", "36", "38"]
ONE_SIZE = "One Size"


def sizes_for(product: dict) -> list[str]:
    """Sizes a product is sold in. Admin-defined sizes win; else by category."""
    custom = product.get("sizes")
    if isinstance(custom, str):
        custom = [s.strip() for s in custom.split(",") if s.strip()]
    if custom:
        return list(custom)
    category = (product.get("category") or "").lower()
    if category in ("pants", "jeans", "trousers", "chinos"):
        return list(PANTS_SIZES)
    if category in ("shirts", "t-shirts", "polo shirts", "sweatshirts", "jackets", "blazers", "hoodies", "sweaters"):
        return list(CLOTHING_SIZES)
    if category in ("shoes", "footwear"):
        return list(FOOTWEAR_SIZES)
    return [ONE_SIZE]


def _whole(value) -> int:
    try:
        return max(int(value or 0), 0)
    except (TypeError, ValueError):
        return 0


def size_stock_of(product: dict | None) -> dict[str, int]:
    """
    Stock for each size, in display order. Products saved before per-size
    stock existed only have a total; it is split evenly across their sizes
    (the first sizes get any remainder) until the admin sets real numbers.
    """
    if not product:
        return {}
    sizes = sizes_for(product)
    saved = product.get("size_stock")
    if isinstance(saved, dict) and saved:
        return {size: _whole(saved.get(size)) for size in sizes}
    base, extra = divmod(_whole(product.get("stock")), len(sizes))
    return {size: base + (1 if i < extra else 0) for i, size in enumerate(sizes)}


def stock_fields(size_stock: dict[str, int]) -> dict:
    """The two product fields that must always change together."""
    return {"size_stock": dict(size_stock), "stock": sum(size_stock.values())}


# ---------------------------------------------------------------------------
# User profile
# ---------------------------------------------------------------------------
def get_user(email: str) -> dict | None:
    email_key = email.strip().lower()
    db = get_firestore()
    if db is not None:
        doc = db.collection("users").document(email_key).get()
        return doc.to_dict() if doc.exists else None
    return _LOCAL_USERS.get(email_key)


def update_user(email: str, data: dict):
    email_key = email.strip().lower()
    db = get_firestore()
    if db is not None:
        db.collection("users").document(email_key).set(data, merge=True)
    elif email_key in _LOCAL_USERS:
        _LOCAL_USERS[email_key].update(data)


# ---------------------------------------------------------------------------
# Newsletter
# ---------------------------------------------------------------------------
_LOCAL_NEWSLETTER = set()


def subscribe_newsletter(email: str) -> bool:
    """Return True if newly subscribed, False if already subscribed."""
    email_key = email.strip().lower()
    db = get_firestore()
    if db is not None:
        ref = db.collection("newsletter").document(email_key)
        if ref.get().exists:
            return False
        ref.set({"email": email_key, "subscribed_at": datetime.now(timezone.utc)})
        return True
    if email_key in _LOCAL_NEWSLETTER:
        return False
    _LOCAL_NEWSLETTER.add(email_key)
    return True


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
ORDER_STATUSES = ["Pending", "Processing", "Shipped", "Delivered", "Cancelled"]
PAYMENT_STATUSES = ["Pending Verification", "Verified", "Rejected", "Cash on Delivery", "Paid"]

_LOCAL_ORDERS: dict[str, dict] = {}
_local_order_counter = 0


class OrderError(Exception):
    pass


def _order_number(seq: int) -> str:
    local_today = datetime.now(timezone.utc).astimezone(ZoneInfo("Asia/Dhaka"))
    return f"MF-{local_today:%Y%m%d}-{seq:04d}"


def trx_id_used(trx_id: str) -> bool:
    trx = trx_id.strip().upper()
    db = get_firestore()
    if db is not None:
        hits = db.collection("orders").where(filter=FieldFilter("payment.trx_id", "==", trx)).limit(1).stream()
        return any(True for _ in hits)
    return any(o.get("payment", {}).get("trx_id") == trx for o in _LOCAL_ORDERS.values())


def _take_stock(product: dict, wanted: dict[str, int]) -> dict:
    """Return the new stock fields after taking `wanted` {size: qty}, or raise OrderError."""
    size_stock = size_stock_of(product)
    for size, qty in wanted.items():
        have = size_stock.get(size, 0)
        if have < qty:
            name = product.get("name", "An item")
            if have == 0:
                raise OrderError(f"'{name}' in size {size} is out of stock.")
            raise OrderError(f"Only {have} of '{name}' in size {size} left in stock.")
        size_stock[size] = have - qty
    return stock_fields(size_stock)


def place_order(order: dict) -> str:
    """
    Atomically check stock per size, reduce it, and save the order.
    `order["items"]` is a list of {product_id, size, quantity, ...}.
    Returns the new order id. Raises OrderError if stock is insufficient.
    """
    needed: dict[str, dict[str, int]] = {}
    for item in order["items"]:
        sizes = needed.setdefault(item["product_id"], {})
        size = item.get("size") or ONE_SIZE
        sizes[size] = sizes.get(size, 0) + int(item["quantity"])

    order = {**order, "created_at": datetime.now(timezone.utc)}
    db = get_firestore()

    if db is None:
        global _local_order_counter
        updates = {}
        for pid, wanted in needed.items():
            product = get_product(pid)
            if not product:
                raise OrderError("A product in your cart is no longer available.")
            updates[pid] = _take_stock(product, wanted)
        for p in SAMPLE_PRODUCTS:
            if p["id"] in updates:
                p.update(updates[p["id"]])
        _local_order_counter += 1
        order_id = _order_number(_local_order_counter)
        _LOCAL_ORDERS[order_id] = {**order, "id": order_id}
        return order_id

    from firebase_admin import firestore

    counter_ref = db.collection("meta").document("order_counter")
    product_refs = {pid: db.collection("products").document(pid) for pid in needed}

    @firestore.transactional
    def _run(transaction):
        snapshots = {pid: ref.get(transaction=transaction) for pid, ref in product_refs.items()}
        counter = counter_ref.get(transaction=transaction)
        updates = {}
        for pid, snap in snapshots.items():
            if not snap.exists:
                raise OrderError("A product in your cart is no longer available.")
            updates[pid] = _take_stock({"id": pid, **snap.to_dict()}, needed[pid])
        seq = (counter.to_dict() or {}).get("value", 0) + 1 if counter.exists else 1
        new_id = _order_number(seq)
        for pid, fields in updates.items():
            transaction.update(product_refs[pid], fields)
        transaction.set(counter_ref, {"value": seq})
        transaction.set(db.collection("orders").document(new_id), order)
        return new_id

    order_id = _run(db.transaction())
    _products_changed()
    return order_id


def _restock(order: dict):
    """Put the items of a cancelled order back into stock, size by size."""
    for item in order.get("items", []):
        product = get_product(item["product_id"])
        if not product:
            continue
        size_stock = size_stock_of(product)
        size = item.get("size") or ONE_SIZE
        if size not in size_stock:  # size was removed from the product since: use its first size
            size = next(iter(size_stock))
        size_stock[size] += int(item["quantity"])
        update_product(item["product_id"], stock_fields(size_stock))


def get_order(order_id: str) -> dict | None:
    db = get_firestore()
    if db is not None:
        doc = db.collection("orders").document(order_id).get()
        return {"id": doc.id, **doc.to_dict()} if doc.exists else None
    order = _LOCAL_ORDERS.get(order_id)
    return dict(order) if order else None


def list_orders(user_email: str | None = None, status: str = "") -> list[dict]:
    db = get_firestore()
    if db is not None:
        query = db.collection("orders")
        if user_email:
            query = query.where(filter=FieldFilter("user_email", "==", user_email.strip().lower()))
        orders = [{"id": d.id, **d.to_dict()} for d in query.stream()]
    else:
        orders = [dict(o) for o in _LOCAL_ORDERS.values()
                  if not user_email or o.get("user_email") == user_email.strip().lower()]
    if status:
        orders = [o for o in orders if o.get("order_status") == status]
    orders.sort(key=lambda o: o.get("created_at") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return orders


def update_order(order_id: str, changes: dict):
    """Apply status changes; puts stock back when an order becomes Cancelled."""
    order = get_order(order_id)
    if not order:
        return
    if changes.get("order_status") == "Cancelled" and order.get("order_status") != "Cancelled":
        _restock(order)
    db = get_firestore()
    if db is not None:
        db.collection("orders").document(order_id).set(changes, merge=True)
    else:
        stored = _LOCAL_ORDERS[order_id]
        for key, value in changes.items():
            if isinstance(value, dict) and isinstance(stored.get(key), dict):
                stored[key].update(value)
            else:
                stored[key] = value
