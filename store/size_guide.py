"""Garment measurements in inches, per category. Measured on the garment laid flat."""

_TOP = ("Chest", "Length", "Sleeve")
_TEE = {"S": (38, 27, 7.5), "M": (40, 28, 8), "L": (42, 29, 8.5), "XL": (44, 30, 9), "XXL": (46, 31, 9.5), "3XL": (48, 32, 10)}
_SHIRT = {"S": (39, 28, 24), "M": (41, 29, 24.5), "L": (43, 30, 25), "XL": (45, 31, 25.5), "XXL": (47, 32, 26)}
_WARM = {"S": (41, 26.5, 24), "M": (43, 27.25, 24.5), "L": (45, 28, 25), "XL": (47, 28.75, 25.5), "XXL": (49, 29.5, 26)}
_PANTS = {"30": (30, 40, 15), "32": (32, 40.5, 15.5), "34": (34, 41, 16), "36": (36, 41.5, 16.5), "38": (38, 42, 17)}

# EU size: foot length in inches and cm, UK size
_SHOES = {"39": (9.6, 24.5, 5), "40": (9.8, 25, 6), "41": (10.2, 26, 7), "42": (10.4, 26.5, 8), "43": (10.8, 27.5, 9), "44": (11, 28, 10)}
_GARMENT_NOTE = "Garment measurements, taken laid flat. They can differ by about 3%."
_SHOE_NOTE = "Measure your foot from heel to longest toe. Between two sizes, take the larger one."

GUIDES = {
    "t-shirts": (_TOP, _TEE), "polo shirts": (_TOP, _TEE), "shirts": (_TOP, _SHIRT),
    **{name: (_TOP, _WARM) for name in ("sweatshirts", "hoodies", "jackets", "sweaters", "blazers")},
    **{name: (("Waist", "Length", "Leg opening"), _PANTS) for name in ("jeans", "pants")},
}


def for_product(product: dict, sizes: list[str]) -> dict | None:
    """Column names and one row per size this product is sold in: (size, [(inches, cm), ...])."""
    category = (product.get("category") or "").lower()
    if category in ("shoes", "footwear"):
        rows = [(size, [(f"{inch:g}", f"{cm:g}"), (uk, uk)]) for size, (inch, cm, uk) in _SHOES.items() if size in sizes]
        return {"columns": ("Foot length", "UK size"), "rows": rows, "note": _SHOE_NOTE} if rows else None
    guide = GUIDES.get(category)
    if not guide:
        return None
    columns, table = guide
    if "short sleeve" in (product.get("name") or "").lower() and table is _SHIRT:
        table = {size: (chest, length, _TEE[size][2] + 1) for size, (chest, length, _) in table.items()}
    rows = [(size, [(f"{v:g}", round(v * 2.54)) for v in table[size]]) for size in sizes if size in table]
    return {"columns": columns, "rows": rows, "note": _GARMENT_NOTE} if rows else None
