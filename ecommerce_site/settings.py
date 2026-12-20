import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

from django.core.exceptions import ImproperlyConfigured

DEV_SECRET_KEY = "dev-insecure-secret-key-change-me"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", DEV_SECRET_KEY)
DEBUG = os.getenv("DJANGO_DEBUG", "True").lower() == "true"
if not DEBUG and SECRET_KEY in ("", DEV_SECRET_KEY, "replace-with-a-secure-secret-key"):
    raise ImproperlyConfigured("Set a long random DJANGO_SECRET_KEY before running with DJANGO_DEBUG=False.")


def _env_list(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]


# Hosts the site answers on. Locally any host works while DEBUG is on; on a
# server list them in DJANGO_ALLOWED_HOSTS (comma separated). Render's own
# address (RENDER_EXTERNAL_HOSTNAME) is added automatically.
ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS") or (["*"] if DEBUG else ["localhost", "127.0.0.1"])
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS if host not in ("*", "localhost", "127.0.0.1")]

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
    "whitenoise.middleware.WhiteNoiseMiddleware",  # serves CSS/JS/images on the server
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
STATIC_ROOT = BASE_DIR / "staticfiles"  # filled by `collectstatic` on the server
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Gzip/Brotli-compressed copies, served by WhiteNoise. (No hashed file
    # names: product image URLs saved in Firestore point to the plain names.)
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

# Sessions live in a signed (tamper-proof) cookie, not in a server file or
# database, so nobody is logged out when a free server restarts.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14  # two weeks

# HTTPS on the server (Render and PythonAnywhere end HTTPS in front of Django).
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.getenv("DJANGO_SECURE_SSL_REDIRECT", "True").lower() == "true"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"

# Product photos uploaded from the admin panel are stored in Firestore (they
# survive server restarts). Only without Firebase do they fall back to this
# local folder.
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
