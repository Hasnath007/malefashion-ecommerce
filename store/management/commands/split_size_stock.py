"""
Give every product a stock number per size.

Products created before per-size stock only had one total. This splits that
total evenly across the product's sizes (the first sizes get any remainder)
and saves it, so admins can then correct the numbers size by size.

    python manage.py split_size_stock            # only products without per-size stock
    python manage.py split_size_stock --dry-run  # show what would change
"""
from django.core.management.base import BaseCommand

from store import firebase_service


class Command(BaseCommand):
    help = "Split each product's total stock across its sizes (one-time migration)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Show the split without saving it.")

    def handle(self, *args, dry_run=False, **options):
        if not firebase_service.is_firebase_connected():
            self.stderr.write("Firebase is not connected; nothing to migrate.")
            return
        changed = 0
        for product in firebase_service.list_products(include_hidden=True):
            if isinstance(product.get("size_stock"), dict) and product["size_stock"]:
                continue
            split = firebase_service.size_stock_of(product)
            shown = ", ".join(f"{size}: {qty}" for size, qty in split.items())
            self.stdout.write(f"{product.get('name')} (total {product.get('stock', 0)}) -> {shown}")
            if not dry_run:
                firebase_service.update_product(product["id"], firebase_service.stock_fields(split))
            changed += 1
        verb = "Would update" if dry_run else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{verb} {changed} product(s)."))
