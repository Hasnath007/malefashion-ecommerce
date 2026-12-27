"""Make the light copy of every product photo now, so no visitor has to wait for one.
Safe to run again: copies that already exist are left alone. The full photos are not changed."""
from concurrent.futures import ThreadPoolExecutor

from django.core.management.base import BaseCommand

from store import firebase_service, image_upload


class Command(BaseCommand):
    help = "Save a small copy of every product photo in Firestore, for phones and product cards."

    def handle(self, *args, **options):
        db = firebase_service.get_firestore()
        if db is None:
            self.stderr.write("Firebase is not connected, so nothing was saved.")
            return
        photos = {doc.id for doc in db.collection(image_upload.COLLECTION).select([]).stream()}
        done = {doc.id for doc in db.collection(image_upload.SMALL_COLLECTION).select([]).stream()}
        with ThreadPoolExecutor(6) as pool:
            sizes = [len(found[0]) for found in pool.map(image_upload.load_small_image, photos - done) if found]
        self.stdout.write(f"{len(sizes)} made ({sum(sizes) / 1e6:.1f} MB), {len(photos & done)} already there.")
