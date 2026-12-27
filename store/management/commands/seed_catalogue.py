"""
Save the shop's clothes and shoes in Firebase: every design, colour, size, stock and photo.

    python manage.py seed_catalogue                    add what is missing
    python manage.py seed_catalogue --hide-old-items   also take products that are not
                                                       in this list off the shop front

Safe to run again: a colour that is already saved is left alone, so prices and
stock changed in the admin panel are kept. Hidden products are not deleted; the
admin can show them again at any time.
"""
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image

from store import designs, firebase_service, image_upload

PHOTOS = Path(settings.BASE_DIR) / "seed_photos"
TEE_SIZES = ["S", "M", "L", "XL", "XXL", "3XL"]

WHITE, BLACK, NAVY = ("White", "#f4f3f0"), ("Black", "#1d1e21"), ("Navy", "#1f2b47")
MAROON, OLIVE, GREY = ("Maroon", "#6a1c2a"), ("Olive", "#5c6140"), ("Grey", "#9a9da1")
SKY, GREEN = ("Sky Blue", "#a3bed8"), ("Green", "#1f4a38")
TAN, BROWN, CHARCOAL = ("Tan", "#a8642f"), ("Brown", "#4e2c1c"), ("Charcoal", "#3d4045")

# photo prefix, design, category, price, rating, description, {photo suffix: colour}
DESIGNS = [
    ("tee", "Essential Crew Tee", "T-Shirts", 550, 4.7, "Everyday crew neck tee in soft cotton jersey, with a regular fit and a ribbed collar.",
     {"navy": NAVY, "white": WHITE, "black": BLACK, "maroon": MAROON, "olive": OLIVE, "grey": GREY, "sky": SKY}),
    ("hoodie", "Pullover Hoodie", "Hoodies", 1650, 4.8, "Midweight pullover hoodie with a kangaroo pocket, a drawstring hood and ribbed cuffs.",
     {"green": GREEN, "black": BLACK, "white": WHITE, "navy": NAVY, "maroon": MAROON, "sand": ("Sand", "#c9b394")}),
    ("check", "Buffalo Check Shirt", "Shirts", 1550, 4.8, "Brushed flannel shirt in a bold check, with two button-down chest pockets.",
     {"red": ("Red Check", "#94202a"), "grey": ("Grey Check", "#5b5a59"), "green": ("Green Check", "#3d6b50")}),
    ("jeans", "Straight Fit Jeans", "Jeans", 1890, 4.7, "Straight leg jeans in sturdy washed denim, with copper rivets and five pockets.",
     {"dark": ("Dark Indigo", "#232c3a"), "blue": ("Mid Blue", "#54759f"), "black": BLACK, "grey": GREY}),
    ("navy", "Sherpa Collar Jacket", "Jackets", 2650, 4.9, "Padded zip jacket with a soft sherpa collar and snap pockets, for cold mornings.",
     {"olive": OLIVE, "navy": NAVY, "black": BLACK}),
    ("polo", "Classic Pique Polo", "Polo Shirts", 850, 4.6, "Pique cotton polo with a two-button placket and ribbed sleeve bands.",
     {"mustard": ("Mustard", "#c8922e"), "navy": NAVY, "white": WHITE, "black": BLACK, "maroon": MAROON, "green": GREEN}),
    ("denim", "Corduroy Collar Denim Jacket", "Jackets", 2450, 4.9, "Raw indigo denim jacket with a corduroy collar and a striped blanket lining.",
     {"indigo": ("Indigo", "#2b3a5c")}),
    ("half", "Short Sleeve Shirt", "Shirts", 1150, 4.5, "Light short sleeve shirt with a chest pocket and a curved hem. Wear it open over a tee.",
     {"sky": SKY, "stone": ("Stone", "#cfc8c1"), "olive": OLIVE, "navy": NAVY}),
    ("knit", "Raglan Knit Sweater", "Sweaters", 1750, 4.7, "Chunky ribbed sweater in a two-tone yarn, with raglan sleeves.",
     {"maroon": MAROON, "navy": NAVY, "charcoal": CHARCOAL}),
    ("orange", "Hooded Parka", "Jackets", 3200, 4.8, "Weatherproof parka with a sherpa lined hood, a storm flap and deep pockets.",
     {"orange": ("Orange", "#d9742a"), "olive": OLIVE, "navy": NAVY}),
    ("sweat", "Everyday Sweatshirt", "Sweatshirts", 1250, 4.6, "Loopback cotton sweatshirt with a relaxed fit and ribbed trims.",
     {"grey": GREY, "navy": NAVY, "maroon": MAROON, "black": BLACK, "white": WHITE}),
    ("bomber", "Copper Bomber Jacket", "Jackets", 2350, 4.8, "Light bomber jacket with a metal zip, ribbed trims and a zipped sleeve pocket.",
     {"copper": ("Copper", "#b5654a")}),
    ("shirt", "Printed Chambray Shirt", "Shirts", 1350, 4.6, "Cotton chambray with a small white print, a chest pocket and a curved hem.",
     {"blue": ("Chambray", "#4f6f8c")}),
    ("graphic", "Chest Print Tee", "T-Shirts", 650, 4.6, "Black cotton jersey tee with a small round chest print.",
     {"black": BLACK}),
    ("gum", "Gum Sole Sneaker", "Shoes", 2450, 4.8, "Low suede sneaker with a padded collar, flat laces and a grippy gum rubber sole.",
     {"cream": ("Cream", "#e2dfd9"), "navy": NAVY, "black": BLACK}),
    ("brogue", "Wingtip Brogue Boot", "Shoes", 3950, 4.9, "Lace-up ankle boot in full grain leather, with punched wingtip details and a stacked heel.",
     {"tan": TAN, "brown": BROWN}),
    ("chelsea", "Leather Chelsea Boot", "Shoes", 3600, 4.8, "Slim leather boot with elastic sides and a pull tab. Works with jeans and with a suit.",
     {"brown": BROWN, "black": BLACK}),
    ("court", "Two-Tone Court Sneaker", "Shoes", 2650, 4.7, "White leather and sand nubuck sneaker with an orange heel tab and a stitched cup sole.",
     {"sand": ("Sand", "#c9b394")}),
    ("loafer", "Horsebit Loafer", "Shoes", 2850, 4.7, "Polished leather loafer with a metal bit, a hand-stitched apron and a low heel.",
     {"cognac": ("Cognac", "#97431d"), "black": BLACK}),
    ("derby", "Leather Derby Shoe", "Shoes", 2990, 4.8, "Smooth leather derby with open lacing, the shoe for offices, weddings and suits.",
     {"tan": TAN, "black": BLACK}),
    ("canvas", "Canvas Low Sneaker", "Shoes", 1350, 4.5, "Light canvas sneaker with cotton laces and a rubber sole, easy with jeans and tees.",
     {"grey": GREY}),
    ("slide", "Woven Strap Slide", "Shoes", 990, 4.5, "Slip-on sandal with a woven strap and a moulded footbed.",
     {"black": BLACK}),
    ("toe", "Toe Loop Leather Sandal", "Shoes", 1190, 4.6, "Open leather sandal with a toe loop and a wide strap, made for hot days and panjabi.",
     {"tan": TAN}),
    ("blazer", "Two-Button Blazer", "Blazers", 4200, 4.9, "Tailored blazer with notch lapels, flap pockets and a full lining. Dress it up with a tie or down with jeans.",
     {"navy": NAVY, "black": BLACK, "charcoal": CHARCOAL}),
    ("oxford", "Oxford Formal Shirt", "Shirts", 1450, 4.8, "Crisp cotton shirt with a button-down collar and a chest pocket, for the office and under a blazer.",
     {"white": WHITE, "sky": SKY, "pink": ("Pink", "#e3bfc1")}),
    ("formal", "Pressed Formal Trousers", "Pants", 1850, 4.7, "Tapered trousers with a sharp front crease. The belt in the photo is not included.",
     {"black": BLACK, "navy": NAVY}),
    ("baggy", "Baggy Fit Jeans", "Jeans", 2100, 4.8, "Loose jeans with a wide leg and a regular waist, made for sneakers and oversized tops.",
     {"light": ("Light Blue", "#8ba6c4"), "washed": ("Mid Blue", "#54759f"), "black": BLACK}),
    ("cargo", "Cuffed Cargo Pants", "Pants", 1950, 4.7, "Relaxed cotton cargos with side pockets, a drawstring waist and elastic cuffs.",
     {"olive": OLIVE, "khaki": ("Khaki", "#b39c77"), "black": BLACK}),
    ("tie", "Paisley Silk-Feel Tie", "Ties", 450, 4.6, "Smooth woven tie with a paisley pattern, 8 cm wide. Finishes a shirt and blazer.",
     {"navy": NAVY, "maroon": MAROON, "green": GREEN}),
]


def _stock(sizes: list[str], seed: str) -> dict[str, int]:
    """Believable stock: most in the middle sizes, now and then a size sold out."""
    pick = random.Random(seed)
    middle = (len(sizes) - 1) / 2
    stock = {s: max(0, round(9 - 2.6 * abs(i - middle)) + pick.randint(-2, 3)) for i, s in enumerate(sizes)}
    if len(sizes) > 1 and pick.random() < 0.4:
        stock[pick.choice([sizes[0], sizes[-1]])] = 0
    return stock


def _products():
    for order, (photo, name, category, price, rating, about, colors) in enumerate(DESIGNS):
        for color_order, (suffix, (color, color_hex)) in enumerate(colors.items()):
            sizes = TEE_SIZES if category == "T-Shirts" else []
            yield f"{designs.slugify(name)}-{designs.slugify(color)}", f"{photo}-{suffix}", {
                **designs.style_fields(name, color, color_hex),
                "category": category, "price": price, "rating": rating, "description": about,
                "sizes": sizes, "on_rail": category not in ("Shoes", "Ties"), "hidden": False,
                "style_order": order, "color_order": color_order,
                **firebase_service.stock_fields(_stock(sizes or firebase_service.sizes_for({"category": category}), f"{photo}-{suffix}")),
            }


TURNED = {"side_url": "-side.webp", "turn_url": "-turn.webp"}  # made by tools/make_turns.mjs, for phones


class Command(BaseCommand):
    help = "Save the shop's designs, colours, stock and photos in Firebase"

    def add_arguments(self, parser):
        parser.add_argument("--hide-old-items", action="store_true")

    def handle(self, *args, **options):
        if not firebase_service.is_firebase_connected():
            self.stderr.write("Firebase is not connected, so nothing was saved.")
            return
        saved = {p["id"]: p for p in firebase_service.list_products(include_hidden=True)}
        wanted = list(_products())
        missing = [entry for entry in wanted if entry[0] not in saved]
        with ThreadPoolExecutor(6) as pool:
            for name in pool.map(self._save, missing):
                self.stdout.write(self.style.SUCCESS(f"Saved: {name}"))
        self.stdout.write(f"{len(missing)} saved, {len(wanted) - len(missing)} already there.")
        # products saved before the phone rail had turned pictures get them now
        flat = [entry for entry in wanted if entry[0] in saved and not saved[entry[0]].get("side_url")
                and saved[entry[0]].get("cutout_url") and (PHOTOS / f"{entry[1]}-side.webp").exists()]
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda entry: firebase_service.update_product(entry[0], self._store(entry[1], TURNED)), flat))
        self.stdout.write(f"{len(flat)} got their turned pictures.")
        if options["hide_old_items"]:
            ours = {entry[0] for entry in wanted}
            for product in saved.values():
                if product["id"] not in ours and not product.get("hidden"):
                    firebase_service.update_product(product["id"], {"hidden": True})
                    self.stdout.write(f"Hidden from the shop: {product.get('name')}")

    def _save(self, entry):
        product_id, photo, data = entry
        firebase_service.update_product(product_id, {**data, **self._store(photo, {"image_url": ".jpg", "cutout_url": "-cut.webp", **TURNED})})
        return data["name"]

    def _store(self, photo, endings):
        """Keep the pictures of one colour in Firestore; return their addresses."""
        urls = {}
        for field, ending in endings.items():
            path = PHOTOS / f"{photo}{ending}"
            if not path.exists():
                continue
            with Image.open(path) as image:
                size = image.size
            urls[field] = image_upload.store_image(path.read_bytes(), path.suffix[1:], size)
        return urls
