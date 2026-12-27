# Where the clothes photos come from

All 19 garments, 9 pairs of shoes and the tie are real photographs from [Unsplash](https://unsplash.com), free to use under the
[Unsplash License](https://unsplash.com/license). They were downloaded as JPEG in December 2026.

| Design | Original photo | Colour photographed | Recoloured on the computer |
|---|---|---|---|
| Essential Crew Tee | [photo-1651761179569](https://images.unsplash.com/photo-1651761179569-4ba2aa054997) | white | black, grey, maroon, navy, olive, sky |
| Pullover Hoodie | [photo-1620799140188](https://images.unsplash.com/photo-1620799140188-3b2a02fd9a77) | white | black, green, maroon, navy, sand |
| Buffalo Check Shirt | [photo-1611312449412](https://images.unsplash.com/photo-1611312449412-6cefac5dc3e4) | grey | green, red |
| Straight Fit Jeans | [photo-1624378439575](https://images.unsplash.com/photo-1624378439575-d8705ad7ae80) | dark | black, blue, grey |
| Sherpa Collar Jacket | [photo-1624548140129](https://images.unsplash.com/photo-1624548140129-74786c5f1279) | navy | black, olive |
| Classic Pique Polo | [photo-1671438118097](https://images.unsplash.com/photo-1671438118097-479e63198629) | white | black, green, maroon, mustard, navy |
| Corduroy Collar Denim Jacket | [photo-1611312449408](https://images.unsplash.com/photo-1611312449408-fcece27cdbb7) | indigo | none |
| Short Sleeve Shirt | [photo-1621773881532](https://images.unsplash.com/photo-1621773881532-fe65715b5137) | stone | navy, olive, sky |
| Raglan Knit Sweater | [photo-1611312449297](https://images.unsplash.com/photo-1611312449297-a69dc9c3987b) | navy | charcoal, maroon |
| Hooded Parka | [photo-1624548140150](https://images.unsplash.com/photo-1624548140150-108c3287f551) | orange | navy, olive |
| Everyday Sweatshirt | [photo-1620799140408](https://images.unsplash.com/photo-1620799140408-edc6dcb6d633) | white | black, grey, maroon, navy |
| Copper Bomber Jacket | [photo-1591047139829](https://images.unsplash.com/photo-1591047139829-d91aecb6caea) | copper | none |
| Printed Chambray Shirt | [photo-1596755094514](https://images.unsplash.com/photo-1596755094514-f87e34085b2c) | blue | none |
| Chest Print Tee | [photo-1618354691373](https://images.unsplash.com/photo-1618354691373-d851c5c3a990) | black | none |
| Two-Button Blazer | [photo-1592343516109](https://images.unsplash.com/photo-1592343516109-362f7bd871aa) | black | navy, charcoal |
| Oxford Formal Shirt | [photo-1732605559386](https://images.unsplash.com/photo-1732605559386-bc59426d1b16) | sky | white, pink |
| Pressed Formal Trousers | [photo-1694447814836](https://images.unsplash.com/photo-1694447814836-c93ab70f7398) | navy (evened out) | black |
| Baggy Fit Jeans | the Straight Fit Jeans photo, with the legs widened on the computer | none | light blue, mid blue, black |
| Cuffed Cargo Pants | [photo-1789110520465](https://images.unsplash.com/photo-1789110520465-efc5ff05c95e) | lavender (not sold) | olive, khaki, black |
| Paisley Silk-Feel Tie | [photo-1779630389516](https://images.unsplash.com/photo-1779630389516-334d96704c83) | navy | maroon, green |

| Shoes | Original photo | Colour photographed | Recoloured on the computer |
|---|---|---|---|
| Gum Sole Sneaker | [photo-1727061180303](https://images.unsplash.com/photo-1727061180303-d91cdeca6f9c) | cream | navy, black |
| Wingtip Brogue Boot | [photo-1638609348722](https://images.unsplash.com/photo-1638609348722-aa2a3a67db26) | tan | brown |
| Leather Chelsea Boot | [photo-1777987601677](https://images.unsplash.com/photo-1777987601677-3059be0e1388) | brown | black |
| Two-Tone Court Sneaker | [photo-1603808033176](https://images.unsplash.com/photo-1603808033176-9d134e6f2c74) | sand | none |
| Horsebit Loafer | [photo-1616406432452](https://images.unsplash.com/photo-1616406432452-07bc5938759d) | cognac | black |
| Leather Derby Shoe | [photo-1625357165350](https://images.unsplash.com/photo-1625357165350-bdbcb6d7d524) | tan | black |
| Canvas Low Sneaker | [photo-1544441892](https://images.unsplash.com/photo-1544441892-83af2e53ea48) | grey | none |
| Woven Strap Slide | [photo-1793993534085](https://images.unsplash.com/photo-1793993534085-5d1ecbf1647a) | black | none |
| Toe Loop Leather Sandal | [photo-1628626126093](https://images.unsplash.com/photo-1628626126093-97c2c464ca5d) | tan | none |

27 colours are the photographed ones and 53 were made by recolouring those photos.

## What was done to each photo

1. The background was cut away, and visible brand labels, hangers, hands and a second tie were painted out.
2. Extra colours were made by changing the cloth's colour while keeping its folds and shadows.
3. Each colour was saved as two files:
   - `<name>.jpg`: JPEG, 1200 x 1500 px, the photo on the shop and product pages
   - `<name>-cut.webp`: WebP with a transparent background, the garment on the rail or the shoe or tie on the shelf

## Where they are stored

`python manage.py seed_catalogue` saves both files in Firebase (Cloud Firestore, collection
`product_images`). Each document in `products` points to its pictures with `image_url` and `cutout_url`.
A photo that an admin uploads is saved in the same place.
