"""
One-time helper script to upload the initial clothing products into
your live Firebase Cloud Firestore 'products' collection.

Usage:
  1. Place firebase-service-account.json in c:\\ECommerce-site\\
  2. Create .env with FIREBASE_CREDENTIALS_PATH=firebase-service-account.json
  3. Run: python seed_firebase.py
"""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ecommerce_site.settings")
django.setup()

from store import firebase_service


def main():
    db = firebase_service.get_firestore()
    if db is None:
        print("ERROR: Firebase is not connected.")
        print("Check that .env exists and FIREBASE_CREDENTIALS_PATH points to your JSON key.")
        return

    for product in firebase_service.SAMPLE_PRODUCTS:
        doc_id = product["id"]
        data = {k: v for k, v in product.items() if k != "id"}
        db.collection("products").document(doc_id).set(data)
        print(f"Uploaded product: {doc_id} - {data['name']}")

    print("\nDone! Your Firestore 'products' collection is now populated.")


if __name__ == "__main__":
    main()
