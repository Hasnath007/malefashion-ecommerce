# Full-Stack Clothing E-Commerce Platform

A full-stack clothing (fashion) e-commerce web application built with **Python Django** and **Firebase**, using the **MaleFashion** frontend template.

## Project Overview

This platform supports core online clothing store workflows—browsing, searching, filtering, cart management, checkout, order tracking, admin/seller product management, and real-time buyer–seller messaging—alongside a unique student-defined headlining feature.

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript (based on the MaleFashion template)
- **Backend:** Python, Django
- **Database & Cloud Services:** Firebase
  - **Cloud Firestore:** Products, users, shopping carts, orders, and inventory
  - **Firebase Authentication:** Secure user registration and login (Customer & Admin/Seller roles)
  - **Product images:** Uploaded from the admin panel and stored in Firestore (`product_images` collection, served at `/images/<id>`), so they survive restarts on free hosts; Firebase Storage would need the paid Blaze plan
  - **Firestore / Realtime Database:** Real-time messaging between buyers and sellers/support

## Functional Requirements

1. **User Accounts:** Register, log in, and manage user profiles (`Customer` and `Admin/Seller` roles).
2. **Product Catalog:** Browse, search, and filter products by category, price, and rating.
3. **Shopping Cart:** Add/remove items, update quantities, and view total cost.
4. **Checkout & Payment:** Enter shipping details and complete secure online payments.
5. **Order Tracking:** View past orders and check current delivery status.
6. **Product Management:** Admins/sellers can add, update, or remove products and manage stock.
7. **Messaging Service:** Real-time messaging between buyers and sellers/customer support for product inquiries and order assistance.

## Non-Functional Requirements

- **Performance:** Pages load quickly (under 2 seconds) even with multiple active users.
- **Security:** Passwords are stored and verified by Firebase Authentication (never in our database), CSRF protection on every form, POST-only actions for cart/order/product changes, and HTTPS in production.
- **Usability:** Clean, intuitive, and mobile-friendly interface.
- **Reliability:** High availability with proper error handling and regular data backups.
- **Scalability:** Modular Django + Firebase architecture supporting growth in products and users.

## Headline Feature

**AI Outfit Builder / Mix & Match Studio**

Customers can interactively combine tops (shirts/t-shirts), bottoms (pants/jeans), and footwear in a single view to preview how items pair together, and add the complete curated outfit to their shopping cart with one click.

## Implementation Status (Current Phase)

| Module | Status | What works |
|---|---|---|
| User Accounts | Done | Firebase Authentication sign in/register, forgot/reset password by email, edit profile, saved shipping address, change password, Customer vs Admin/Seller roles |
| Clothing rail (home page) | Done | 3D rail (three.js) with every design from Firestore: garments turn to face you one by one, colour buttons re-dye them, a click opens the photo, and the garment leaves its hanger when it is added to the cart |
| Designs, colours, sizes | Done | One Firestore document per colour, grouped into designs by `style`; each colour has its own photo, sizes and stock. Colour and size filters, size guide in inches/cm |
| Product Catalog | Done | Browse, search, filter (category, max price, rating), sort, product details page with per-size availability (sold-out sizes crossed out, "only N left" per size), hover-zoom and full-screen image viewer (drag to move); zoom never goes past the photo's real resolution, so it stays sharp (upload photos 1000 px+ for deep zoom) |
| Shopping Cart | Done | Size-aware items, quantity limits by the chosen size's stock, guest cart merged on sign in, per-user cart in Firestore |
| Checkout & Payment | Done | Shipping address step, delivery charge (Dhaka ৳60 / outside ৳120), bKash / Nagad / Cash on Delivery |
| Order status (My Orders) | Basic | Customers see their orders, payment status and delivery progress |
| Admin / Seller Panel | Done | Products & per-size stock management (a stock box for every size, sold-out sizes highlighted; validated form: price > ৳0, whole-number stock, no duplicate names, category matching), orders move forward only and unpaid bKash/Nagad orders must be verified before shipping, admin role re-checked on every request, product photo upload with preview (JPG/PNG/WEBP, 5 MB, auto-resized to 1600 px, stored in Firestore), order list with filters, payment verification, order status updates |
| Messaging Service | Next phase | — |
| Headline Feature | Next phase | — |

### How the bKash / Nagad payment works

The store uses the manual **Send Money + Transaction ID** method that many Bangladeshi online shops use:

1. At checkout the customer chooses **bKash**, **Nagad**, or **Cash on Delivery**.
2. For bKash/Nagad, the page shows the store's receiving number and the exact total.
3. The customer sends the money from their own app, then enters their sending number and the **Transaction ID (TrxID)** from the SMS.
4. The order is saved with payment status **Pending Verification**. Stock is reduced in a Firestore transaction so two buyers can't buy the last item twice. A TrxID can only be used once.
5. The admin checks the merchant account and clicks **Payment received** (order moves to *Processing*) or **Reject payment** (order is cancelled and stock is restored).
6. Cash on Delivery orders become **Paid** when the admin marks them *Delivered*.

Store numbers are set in `.env` (`STORE_BKASH_NUMBER`, `STORE_NAGAD_NUMBER`). While `PAYMENT_DEMO_MODE=True` the payment page warns that the numbers are samples.

### How sign-in works (Firebase Authentication)

- **Passwords** are kept by **Firebase Authentication**. The site checks them through Firebase's sign-in API, so it needs the project's **Web API Key** (`FIREBASE_WEB_API_KEY` in `.env`).
- **Profiles and roles** (`customer`, `seller`, `admin`) are kept in the Firestore `users` collection, one document per email.
- Users added in **Firebase Console → Authentication → Add user** can sign in. They get a customer profile on their first sign-in.
- To make someone an admin, run `python manage.py create_admin --email them@example.com --name "Name"`, or change their `role` to `admin` in Firestore.
- Accounts from before Firebase Authentication (password hash in Firestore) are moved to Firebase Authentication automatically on their next sign-in.

### Forgot password (customers)

1. On **Sign in**, the customer clicks **Forgot password?** and enters their email (`/forgot-password/`).
2. Firebase emails a one-time reset link (valid for 1 hour). The page shows the same message whether or not the email is registered, so it cannot be used to find out who has an account. One request per minute per browser.
3. The link opens **Choose a new password** (`/reset-password/`), where the customer types the new password twice. Expired or already-used links show a clear message with a button to request a new one.
4. To make the email link open our themed page instead of Firebase's default page: Firebase Console → **Authentication → Templates → Password reset → ✏️ → Customize action URL** → `http://localhost:8001/reset-password/` (use the live domain in production). Firebase's default page also works without this step.
5. **Keeping the email out of Spam.** Firebase sends from a shared `noreply@<project>.firebaseapp.com` address, which Gmail often files as Spam. Set `EMAIL_HOST_USER` (a Gmail address) and `EMAIL_HOST_PASSWORD` (that account's 16-character **App Password**: Google Account → Security → 2-Step Verification on → App passwords) in `.env`. Firebase then only creates the one-time code, and the site sends a branded email from that Gmail account over SMTP, with the link pointing straight to `/reset-password/`. Leave both empty to fall back to Firebase's own email.

### Project structure

```
store/
  auth_service.py          Sign in / register / password change with Firebase Authentication
  firebase_service.py      Firestore access: user profiles, products, carts, orders, newsletter
  image_upload.py          Checks, resizes and saves admin-uploaded product photos
  views/
    accounts.py            User Accounts
    catalog.py             Product Catalog
    cart.py                Shopping Cart
    checkout.py            Checkout & Payment, My Orders
    admin.py               Admin/Seller panel
  templates/store/         MaleFashion-themed pages (partials start with "_")
  templatetags/            Star ratings, size and status helpers
  management/commands/     create_admin command
seed_photos/               Photos and cut-outs used by the seed_catalogue command
seed_firebase.py           Uploads the older sample products to Firestore
```

## Setup Instructions

1. **Clone the repository:**
   ```bash
   git clone <your-repo-url>
   cd ECommerce-site
   ```
2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure Firebase:**
   - Create a Firebase project and enable **Firestore Database** and **Authentication → Email/Password**.
   - Download the service account key JSON into the project folder (never commit it).
   - Copy `.env.example` to `.env` and set `FIREBASE_CREDENTIALS_PATH`, `FIREBASE_WEB_API_KEY` (Project settings → General → Web API Key) and the store payment numbers.
5. **Load sample products and create an admin:**
   ```bash
   python manage.py seed_catalogue      # 14 designs in 48 colours, with photos and stock
   python manage.py create_admin --email admin@yourstore.com --name "Store Admin" --set-password
   ```
   (Leave out `--set-password` to promote a user you already added in Firebase Console.)
6. **Run the development server:**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```
   Open http://127.0.0.1:8000/ (admin panel: http://127.0.0.1:8000/admin-login/).

## Deployment

The site is ready for **Render's free plan** (one web service runs frontend and
backend; data stays in Firebase). Step-by-step guide: [DEPLOY_RENDER.md](DEPLOY_RENDER.md).

- `render.yaml` describes the service (build: install + `collectstatic` + `migrate`, start: `gunicorn`).
- Production settings come from environment variables: `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` (Render's own address is added automatically), HTTPS-only cookies and HSTS.
- Static files are served by WhiteNoise; sessions are signed cookies; uploaded photos live in Firestore, so nothing is lost when the free server restarts.

## Submission Deliverables

- **GitHub Repository:** Full source code with this `README.md`.
- **Prompts Log:** [prompts_log.txt](prompts_log.txt) listing the main prompts used during development, in organized English and grouped by topic.
