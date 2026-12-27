"""
Copy product photos that were uploaded to the local media/ folder into
Firestore, and point the products at the new /images/... address.

Needed once before deploying to a host whose disk is wiped on restart
(e.g. Render). The local files are left in place.

    python manage.py move_images_to_firestore --dry-run
    python manage.py move_images_to_firestore
"""
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand

from store import firebase_service, image_upload


class Command(BaseCommand):
    help = "Move admin-uploaded product photos from media/ into Firestore."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="List what would move without changing anything.")

    def handle(self, *args, dry_run=False, **options):
        if not firebase_service.is_firebase_connected():
            self.stderr.write("Firebase is not connected; nothing to move.")
            return
        prefix = f"{settings.MEDIA_URL}{image_upload.FOLDER}/"
        moved = 0
        for product in firebase_service.list_products(include_hidden=True):
            url = product.get("image_url", "")
            if not url.startswith(prefix):
                continue
            path = Path(settings.MEDIA_ROOT) / image_upload.FOLDER / Path(url[len(prefix):]).name
            if not path.is_file():
                self.stderr.write(f"{product.get('name')}: file {path.name} is missing, skipped.")
                continue
            if dry_run:
                self.stdout.write(f"{product.get('name')}: {url} would move to Firestore")
                moved += 1
                continue
            upload = SimpleUploadedFile(path.name, path.read_bytes())
            new_url, _ = image_upload.save_product_image(upload)
            firebase_service.update_product(product["id"], {"image_url": new_url})
            self.stdout.write(f"{product.get('name')}: {url} -> {new_url}")
            moved += 1
        verb = "Would move" if dry_run else "Moved"
        self.stdout.write(self.style.SUCCESS(f"{verb} {moved} photo(s)."))
