"""
Firebase integration service for User Accounts and Product Catalog.

When FIREBASE_CREDENTIALS_PATH points to a valid Firebase service account JSON,
this module reads and writes directly to Cloud Firestore. Otherwise, it falls
back to local in-memory sample data so the site can be tested immediately.
"""
import hashlib
import os
from pathlib import Path
from django.conf import settings

_firestore_client = None
_firebase_initialized = False

# Sample clothing catalog used when Firebase credentials are not yet configured.
SAMPLE_PRODUCTS = [
    {
        "id": "p1",
        "name": "Piqué Biker Jacket",
        "category": "Jackets",
        "price": 5400,
        "rating": 4.8,
        "stock": 24,
        "description": "Tailored monochrome jacket with a sharp silhouette for cool evenings.",
        "image_url": "/static/img/product/product-1.jpg",
    },
    {
        "id": "p2",
        "name": "Classic Oxford Shirt",
        "category": "Shirts",
        "price": 1850,
        "rating": 4.6,
        "stock": 50,
        "description": "Breathable 100% cotton tailored shirt ideal for office and smart-casual wear.",
        "image_url": "/static/img/product/product-2.jpg",
    },
    {
        "id": "p3",
        "name": "Multi-pocket Chest Bag",
        "category": "Accessories",
        "price": 1200,
        "rating": 4.5,
        "stock": 18,
        "description": "Compact everyday crossbody bag crafted from water-resistant canvas.",
        "image_url": "/static/img/product/product-3.jpg",
    },
    {
        "id": "p4",
        "name": "Diagonal Textured Cap",
        "category": "Accessories",
        "price": 750,
        "rating": 4.9,
        "stock": 12,
        "description": "Structured minimalist cap designed for effortless street style.",
        "image_url": "/static/img/product/product-4.jpg",
    },
    {
        "id": "p5",
        "name": "Ankle Boots Leather",
        "category": "Footwear",
        "price": 4100,
        "rating": 4.7,
        "stock": 8,
        "description": "Clean leather boots built to pair seamlessly with denim or chinos.",
        "image_url": "/static/img/product/product-5.jpg",
    },
    {
        "id": "p6",
        "name": "Minimalist Cotton T-Shirt",
        "category": "T-Shirts",
        "price": 850,
        "rating": 4.9,
        "stock": 35,
        "description": "Relaxed-fit crew neck t-shirt crafted from durable combed cotton.",
        "image_url": "/static/img/product/product-6.jpg",
    },
]

_LOCAL_USERS = {}


def get_firestore():
    global _firestore_client, _firebase_initialized
    if _firebase_initialized:
        return _firestore_client

    _firebase_initialized = True
    cred_path = getattr(settings, "FIREBASE_CREDENTIALS_PATH", "")
    if not cred_path:
        return None

    full_path = Path(cred_path)
    if not full_path.is_absolute():
        full_path = Path(settings.BASE_DIR) / cred_path

    if not full_path.exists():
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            cred = credentials.Certificate(str(full_path))
            firebase_admin.initialize_app(cred)
        _firestore_client = firestore.client()
    except Exception:
        _firestore_client = None

    return _firestore_client


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def list_products(search="", category="", max_price=None, min_rating=None):
    db = get_firestore()
    if db is not None:
        docs = db.collection("products").stream()
        products = [{"id": d.id, **d.to_dict()} for d in docs]
    else:
        products = list(SAMPLE_PRODUCTS)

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


def register_user(full_name: str, email: str, password: str, role: str = "customer"):
    email_key = email.strip().lower()
    if role not in ("customer", "seller"):
        role = "customer"

    db = get_firestore()
    user_data = {
        "full_name": full_name.strip(),
        "email": email_key,
        "password_hash": _hash_password(password),
        "role": role,
    }

    if db is not None:
        doc_ref = db.collection("users").document(email_key)
        if doc_ref.get().exists:
            return None, "An account with this email already exists."
        doc_ref.set(user_data)
    else:
        if email_key in _LOCAL_USERS:
            return None, "An account with this email already exists."
        _LOCAL_USERS[email_key] = user_data

    return {"full_name": user_data["full_name"], "email": email_key, "role": role}, None


def authenticate_user(email: str, password: str):
    email_key = email.strip().lower()
    pw_hash = _hash_password(password)

    db = get_firestore()
    if db is not None:
        doc = db.collection("users").document(email_key).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
    else:
        data = _LOCAL_USERS.get(email_key)
        if not data:
            return None

    if data.get("password_hash") != pw_hash:
        return None

    return {
        "full_name": data.get("full_name", ""),
        "email": data.get("email", email_key),
        "role": data.get("role", "customer"),
    }


def is_firebase_connected() -> bool:
    return get_firestore() is not None
