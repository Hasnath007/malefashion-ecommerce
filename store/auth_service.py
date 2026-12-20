"""
User authentication with Firebase Authentication.

- Passwords live in Firebase Authentication (Firebase hashes and protects them).
- Each user's profile and role (customer / seller / admin) live in the
  Firestore 'users' collection, keyed by email.
- Users created in the Firebase Console (Authentication > Add user) can sign in;
  a customer profile is created for them on their first sign-in.
- Accounts from the old system (password hash stored in Firestore) are moved to
  Firebase Authentication automatically the first time they sign in.
- Forgotten passwords: Firebase emails the customer a one-time reset link; the
  new password is then set on our own "Reset password" page (or Firebase's page).

Checking a password needs the project's Web API Key (FIREBASE_WEB_API_KEY in .env),
because the Admin SDK can create users but cannot verify passwords.
"""
import hashlib
import json
import secrets
import smtplib
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.template.loader import render_to_string

from . import firebase_service

API_URL = "https://identitytoolkit.googleapis.com/v1/accounts:{method}?key={key}"
MIN_PASSWORD_LENGTH = 6


class AuthError(Exception):
    """A sign-in / registration problem with a message safe to show the user."""


def is_configured() -> bool:
    return bool(getattr(settings, "FIREBASE_WEB_API_KEY", ""))


def _profile(data: dict, email: str) -> dict:
    return {
        "full_name": data.get("full_name") or email.split("@")[0],
        "email": email,
        "role": data.get("role", "customer"),
    }


def _auth():
    from firebase_admin import auth
    return auth


def _delete_field():
    from firebase_admin import firestore
    return firestore.DELETE_FIELD


def _auth_user(email: str):
    """The Firebase Authentication user for this email, or None."""
    auth = _auth()
    try:
        return auth.get_user_by_email(email)
    except auth.UserNotFoundError:
        return None


# ---------------------------------------------------------------------------
# Password checks
# ---------------------------------------------------------------------------
def _call_firebase(method: str, payload: dict) -> tuple[dict, str]:
    """
    Call the Firebase Authentication REST API.
    Returns (response, "") on success or ({}, ERROR_CODE) when Firebase refuses.
    """
    request = urllib.request.Request(
        API_URL.format(method=method, key=settings.FIREBASE_WEB_API_KEY),
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode() or "{}"), ""
    except urllib.error.HTTPError as exc:
        try:
            code = json.loads(exc.read().decode()).get("error", {}).get("message", "")
        except (ValueError, AttributeError):
            code = ""
        if code.startswith(("API_KEY_INVALID", "INVALID_API_KEY")) or "API key not valid" in code:
            raise AuthError("Sign-in is misconfigured (invalid FIREBASE_WEB_API_KEY).")
        return {}, code or "UNKNOWN_ERROR"
    except urllib.error.URLError:
        raise AuthError("Could not reach Firebase. Check your internet connection and try again.")


def _firebase_password_ok(email: str, password: str) -> bool:
    """Ask Firebase Authentication whether the email/password pair is correct."""
    if not is_configured():
        return False
    _, code = _call_firebase("signInWithPassword", {"email": email, "password": password, "returnSecureToken": False})
    if code:
        if code.startswith("USER_DISABLED"):
            raise AuthError("This account has been disabled. Please contact the store.")
        if code.startswith("TOO_MANY_ATTEMPTS_TRY_LATER"):
            raise AuthError("Too many failed attempts. Please wait a few minutes and try again.")
        if code.startswith(("PASSWORD_LOGIN_DISABLED", "OPERATION_NOT_ALLOWED")):
            raise AuthError("Email/Password sign-in is turned off in Firebase Console (Authentication > Sign-in method).")
        return False  # wrong email/password
    return True


def _legacy_password_ok(password: str, stored_hash: str) -> bool:
    """Passwords from before Firebase Authentication (PBKDF2, or older SHA-256)."""
    if not stored_hash:
        return False
    if "$" in stored_hash:
        return check_password(password, stored_hash)
    return stored_hash == hashlib.sha256(password.encode("utf-8")).hexdigest()


def _move_to_firebase_auth(email: str, password: str, data: dict):
    """Create (or sync) the Firebase Authentication user and drop the old hash."""
    auth = _auth()
    user = _auth_user(email)
    if user is None:
        user = auth.create_user(email=email, password=password, display_name=data.get("full_name") or None)
    else:
        auth.update_user(user.uid, password=password)
    firebase_service.update_user(email, {"uid": user.uid, "password_hash": _delete_field()})


# ---------------------------------------------------------------------------
# Public API used by the views and the create_admin command
# ---------------------------------------------------------------------------
def sign_in(email: str, password: str) -> dict:
    """Return the user's profile, or raise AuthError."""
    email = email.strip().lower()
    if not email or not password:
        raise AuthError("Please enter your email and password.")

    if not firebase_service.is_firebase_connected():
        data = firebase_service._LOCAL_USERS.get(email)
        if data and _legacy_password_ok(password, data.get("password_hash", "")):
            return _profile(data, email)
        raise AuthError("Invalid email or password.")

    data = firebase_service.get_user(email) or {}

    if _firebase_password_ok(email, password):
        if not data:  # e.g. created in the Firebase Console
            user = _auth_user(email)
            data = {
                "full_name": (user.display_name if user else "") or email.split("@")[0],
                "email": email,
                "role": "customer",
                "uid": user.uid if user else "",
            }
            firebase_service.update_user(email, data)
        elif data.get("password_hash"):
            firebase_service.update_user(email, {"password_hash": _delete_field()})
        return _profile(data, email)

    if data.get("password_hash") and _legacy_password_ok(password, data["password_hash"]):
        # Only move the account once Firebase can verify passwords; otherwise the
        # user could not sign in again after the old hash is removed.
        if is_configured():
            _move_to_firebase_auth(email, password, data)
        return _profile(data, email)

    if not is_configured() and _auth_user(email) is not None:
        raise AuthError("Sign-in is not set up yet: add FIREBASE_WEB_API_KEY to the .env file.")
    raise AuthError("Invalid email or password.")


def register(full_name: str, email: str, password: str) -> dict:
    """Create a customer account in Firebase Authentication + Firestore profile."""
    full_name = full_name.strip()
    email = email.strip().lower()
    if not full_name or not email:
        raise AuthError("Please fill in your name and email.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")

    if not firebase_service.is_firebase_connected():
        if email in firebase_service._LOCAL_USERS:
            raise AuthError("An account with this email already exists.")
        firebase_service._LOCAL_USERS[email] = {
            "full_name": full_name, "email": email, "role": "customer", "password_hash": make_password(password),
        }
        return _profile(firebase_service._LOCAL_USERS[email], email)

    if not is_configured():
        raise AuthError("Registration is not set up yet: add FIREBASE_WEB_API_KEY to the .env file.")

    auth = _auth()
    if firebase_service.get_user(email) or _auth_user(email):
        raise AuthError("An account with this email already exists. Please sign in.")
    try:
        user = auth.create_user(email=email, password=password, display_name=full_name)
    except auth.EmailAlreadyExistsError:
        raise AuthError("An account with this email already exists. Please sign in.")
    except ValueError:
        raise AuthError("Please enter a valid email address.")

    data = {"full_name": full_name, "email": email, "role": "customer", "uid": user.uid}
    firebase_service.update_user(email, data)
    return _profile(data, email)


def change_password(email: str, current_password: str, new_password: str):
    """Verify the current password, then set the new one. Raises AuthError."""
    if len(new_password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"New password must be at least {MIN_PASSWORD_LENGTH} characters.")
    try:
        sign_in(email, current_password)
    except AuthError as exc:
        if "Invalid email or password" in str(exc):
            raise AuthError("Your current password is incorrect.")
        raise

    email = email.strip().lower()
    if not firebase_service.is_firebase_connected():
        firebase_service._LOCAL_USERS[email]["password_hash"] = make_password(new_password)
        return
    user = _auth_user(email)
    if user is None:
        raise AuthError("Account not found.")
    _auth().update_user(user.uid, password=new_password)


def save_admin(full_name: str, email: str, role: str = "admin", password: str | None = None) -> str:
    """
    Give an account the admin/seller role, creating the Firebase Authentication
    user if needed. Returns 'created', 'promoted' or 'updated'.
    """
    email = email.strip().lower()
    auth = _auth()
    user = _auth_user(email)
    if user is None:
        if not password:
            raise AuthError("This email has no Firebase account yet, so a password is required.")
        user = auth.create_user(email=email, password=password, display_name=full_name)
        outcome = "created"
    else:
        changes = {"display_name": full_name} if full_name else {}
        if password:
            changes["password"] = password
        if changes:
            auth.update_user(user.uid, **changes)
        outcome = "updated" if password else "promoted"

    profile = {"email": email, "role": role, "uid": user.uid, "password_hash": _delete_field()}
    if full_name:
        profile["full_name"] = full_name
    firebase_service.update_user(email, profile)
    return outcome


# ---------------------------------------------------------------------------
# Forgotten password (customers)
# ---------------------------------------------------------------------------
_RESET_LINK_ERRORS = {
    "EXPIRED_OOB_CODE": "This reset link has expired. Please request a new one.",
    "INVALID_OOB_CODE": "This reset link is invalid or has already been used. Please request a new one.",
    "USER_DISABLED": "This account has been disabled. Please contact the store.",
    "USER_NOT_FOUND": "This account no longer exists.",
}


def send_password_reset(email: str, reset_url: str = ""):
    """
    Ask Firebase to email a password-reset link.

    Says nothing about whether the email is registered (so the form cannot be used
    to find out who has an account). Old-system accounts are first moved to
    Firebase Authentication so the link works for them too.
    """
    email = email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise AuthError("Please enter a valid email address.")
    if not firebase_service.is_firebase_connected():
        raise AuthError("Password reset is unavailable: the site is not connected to Firebase "
                        "(the service account key file is missing or invalid).")
    if not is_configured():
        raise AuthError("Password reset is not set up yet: add FIREBASE_WEB_API_KEY to the .env file.")

    data = firebase_service.get_user(email) or {}
    if data.get("password_hash") and _auth_user(email) is None:
        # Old account: give it a Firebase user with an unguessable temporary
        # password; the customer chooses the real one through the reset link.
        _move_to_firebase_auth(email, secrets.token_urlsafe(24), data)

    if reset_url and email_sending_configured():
        _email_reset_link(email, reset_url)
        return

    _, code = _call_firebase("sendOobCode", {"requestType": "PASSWORD_RESET", "email": email})
    if code.startswith("TOO_MANY_ATTEMPTS_TRY_LATER") or code.startswith("RESET_PASSWORD_EXCEED_LIMIT"):
        raise AuthError("Too many reset requests. Please wait a while and try again.")
    if code and not code.startswith("EMAIL_NOT_FOUND"):
        raise AuthError("We could not send the reset email right now. Please try again later.")


def email_sending_configured() -> bool:
    """True when a Gmail address and App Password are set in .env."""
    return bool(settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)


def _email_reset_link(email: str, reset_url: str):
    """
    Let Firebase create the one-time reset code, but send the email ourselves
    from the store's Gmail account so it reaches the inbox instead of Spam.
    The link opens our own /reset-password/ page.
    """
    from firebase_admin import exceptions as fb_exceptions

    user = _auth_user(email)
    if user is None or user.disabled:
        return  # stay silent: the form must not reveal who has an account

    try:
        firebase_link = _auth().generate_password_reset_link(email)
    except fb_exceptions.ResourceExhaustedError:
        raise AuthError("Too many reset requests. Please wait a while and try again.")
    except fb_exceptions.FirebaseError:
        raise AuthError("We could not send the reset email right now. Please try again later.")

    oob_code = urllib.parse.parse_qs(urllib.parse.urlparse(firebase_link).query).get("oobCode", [""])[0]
    if not oob_code:
        raise AuthError("We could not send the reset email right now. Please try again later.")
    link = f"{reset_url}?" + urllib.parse.urlencode({"mode": "resetPassword", "oobCode": oob_code})

    data = firebase_service.get_user(email) or {}
    context = {"name": data.get("full_name") or user.display_name or "", "link": link, "email": email}
    try:
        send_mail(
            subject="Reset your MaleFashion password",
            message=render_to_string("store/emails/password_reset.txt", context),
            html_message=render_to_string("store/emails/password_reset.html", context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
    except smtplib.SMTPAuthenticationError:
        raise AuthError("Email is misconfigured (Gmail rejected EMAIL_HOST_USER / EMAIL_HOST_PASSWORD).")
    except (smtplib.SMTPException, OSError):
        raise AuthError("We could not send the reset email right now. Please try again later.")


def check_reset_code(oob_code: str) -> str:
    """Return the email a reset link belongs to, or raise AuthError."""
    if not oob_code:
        raise AuthError(_RESET_LINK_ERRORS["INVALID_OOB_CODE"])
    if not is_configured():
        raise AuthError("Password reset is not set up yet: add FIREBASE_WEB_API_KEY to the .env file.")
    response, code = _call_firebase("resetPassword", {"oobCode": oob_code})
    if code:
        raise AuthError(_RESET_LINK_ERRORS.get(code.split(" ")[0], _RESET_LINK_ERRORS["INVALID_OOB_CODE"]))
    return response.get("email", "")


def reset_password(oob_code: str, new_password: str) -> str:
    """Set a new password using the code from the reset email. Returns the email."""
    if len(new_password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    email = check_reset_code(oob_code)
    response, code = _call_firebase("resetPassword", {"oobCode": oob_code, "newPassword": new_password})
    if code:
        if code.startswith("WEAK_PASSWORD"):
            raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
        raise AuthError(_RESET_LINK_ERRORS.get(code.split(" ")[0], _RESET_LINK_ERRORS["INVALID_OOB_CODE"]))
    email = (response.get("email") or email).lower()
    if (firebase_service.get_user(email) or {}).get("password_hash"):
        firebase_service.update_user(email, {"password_hash": _delete_field()})
    return email
