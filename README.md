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
  - **Firebase Storage:** Product image storage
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
- **Security:** Encrypted passwords (via Firebase Authentication) and HTTPS connections for all transactions.
- **Usability:** Clean, intuitive, and mobile-friendly interface.
- **Reliability:** High availability with proper error handling and regular data backups.
- **Scalability:** Modular Django + Firebase architecture supporting growth in products and users.

## Headline Feature

**AI Outfit Builder / Mix & Match Studio**

Customers can interactively combine tops (shirts/t-shirts), bottoms (pants/jeans), and footwear in a single view to preview how items pair together, and add the complete curated outfit to their shopping cart with one click.

## Setup Instructions (Planned)

> Detailed environment variables and exact run commands will be updated as the Django project is scaffolded.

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
   pip install django firebase-admin python-dotenv
   ```
4. **Configure Firebase:**
   - Create a Firebase project and enable **Authentication**, **Firestore Database**, and **Storage**.
   - Download the service account key JSON and configure its path in `.env` (never commit secrets to GitHub).
5. **Run the development server:**
   ```bash
   python manage.py runserver
   ```

## Submission Deliverables

- **GitHub Repository:** Full source code with this `README.md`.
- **Prompts Log:** [prompts_log.txt](prompts_log.txt) documenting all organized English prompts used during development.
