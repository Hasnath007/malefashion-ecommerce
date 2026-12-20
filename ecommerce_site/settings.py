import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-secret-key-change-me")
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "store",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "ecommerce_site.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "store.context_processors.cart_summary",
            ],
        },
    },
]

WSGI_APPLICATION = "ecommerce_site.wsgi.application"

# Minimal SQLite database solely for Django sessions/messages/admin framework.
# Application data (users, products, orders, chat) is designed for Firebase Firestore.
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []

# Product photos uploaded from the admin panel are saved here; Firestore keeps
# only their URL (e.g. /media/products/<id>.jpg).
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
PRODUCT_IMAGE_MAX_MB = 5
PRODUCT_IMAGE_MAX_SIDE = 1600  # larger photos are scaled down to keep pages fast
DATA_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

FIREBASE_CREDENTIALS_PATH = os.getenv("FIREBASE_CREDENTIALS_PATH", "")
FIREBASE_STORAGE_BUCKET = os.getenv("FIREBASE_STORAGE_BUCKET", "")

# ---------------------------------------------------------------------------
# Checkout & payment (store's receiving numbers for manual bKash / Nagad)
# Demo numbers are used until real ones are set in .env.
# ---------------------------------------------------------------------------
STORE_BKASH_NUMBER = os.getenv("STORE_BKASH_NUMBER", "01700-000000")
STORE_NAGAD_NUMBER = os.getenv("STORE_NAGAD_NUMBER", "01800-000000")
PAYMENT_DEMO_MODE = os.getenv("PAYMENT_DEMO_MODE", "True").lower() == "true"
DELIVERY_FEE_INSIDE_DHAKA = 60
DELIVERY_FEE_OUTSIDE_DHAKA = 120

# Firebase Authentication: the Web API Key is needed to check passwords at sign-in.
# Firebase Console > Project settings > General > "Web API Key".
FIREBASE_WEB_API_KEY = os.getenv("FIREBASE_WEB_API_KEY", "")

# Outgoing email (password-reset links). With a Gmail address and its 16-character
# App Password set in .env, reset emails are sent from that Gmail account, which
# Gmail trusts far more than Firebase's shared noreply@<project>.firebaseapp.com
# sender (those often land in Spam). Leave them empty to let Firebase send instead.
EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_USE_TLS = True
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "").replace(" ", "")
EMAIL_TIMEOUT = 15
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
DEFAULT_FROM_EMAIL = f"MaleFashion <{EMAIL_HOST_USER}>" if EMAIL_HOST_USER else "webmaster@localhost"
