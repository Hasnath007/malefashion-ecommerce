"""
Upload the men's clothing sample catalog to the Firestore 'products' collection.

Usage:
  python seed_firebase.py                # add/update products, keep current stock
  python seed_firebase.py --reset-stock  # also reset stock to the sample values
                                         # (split evenly across each product's sizes)

Earlier sample items that are not men's clothing (bags, perfume, cufflinks,
scarf) are removed from Firestore.
"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecommerce_site.settings")
django.setup()

from store import firebase_service  # noqa: E402

REMOVED_PRODUCT_IDS = ["p6", "p7", "p10", "p11", "p13", "p14"]


def main():
    db = firebase_service.get_firestore()
    if db is None:
        print("ERROR: Firebase is not connected.")
        print("Check that .env exists and FIREBASE_CREDENTIALS_PATH points to your JSON key.")
        return

    reset_stock = "--reset-stock" in sys.argv
    for product in firebase_service.SAMPLE_PRODUCTS:
        doc_id = product["id"]
        data = {k: v for k, v in product.items() if k != "id"}
        ref = db.collection("products").document(doc_id)
        existing = ref.get()
        if existing.exists and not reset_stock:
            current = existing.to_dict()
            data["stock"] = current.get("stock", data["stock"])
            if current.get("size_stock"):
                data["size_stock"] = current["size_stock"]
        data.update(firebase_service.stock_fields(firebase_service.size_stock_of(data)))
        ref.set(data)
        print(f"Uploaded {doc_id}: {data['name']} (stock {data['stock']})")

    for doc_id in REMOVED_PRODUCT_IDS:
        ref = db.collection("products").document(doc_id)
        if ref.get().exists:
            ref.delete()
            print(f"Removed non-clothing item {doc_id}")

    print("\nDone! Firestore 'products' now holds the men's clothing catalog.")


if __name__ == "__main__":
    main()
