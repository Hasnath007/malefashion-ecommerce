"""
User authentication with Firebase Authentication.

- Passwords live in Firebase Authentication (Firebase hashes and protects them).
- Each user's profile and role (customer / seller / admin) live in the
  Firestore 'users' collection, keyed by email.
- Users created in the Firebase Console (Authentication > Add user) can sign in;
  a customer profile is created for them on their first sign-in.
- Accounts from the old system (password hash stored in Firestore) are moved to
  Firebase Authentication automatically the first time they sign in.

Checking a password needs the project's Web API Key (FIREBASE_WEB_API_KEY in .env),
because the Admin SDK can create users but cannot verify passwords.
"""
import hashlib
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password

from . import firebase_service

SIGN_IN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={key}"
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
def _firebase_password_ok(email: str, password: str) -> bool:
    """Ask Firebase Authentication whether the email/password pair is correct."""
    if not is_configured():
        return False
    body = json.dumps({"email": email, "password": password, "returnSecureToken": False}).encode()
    request = urllib.request.Request(
        SIGN_IN_URL.format(key=settings.FIREBASE_WEB_API_KEY),
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            return True
    except urllib.error.HTTPError as exc:
        try:
            code = json.loads(exc.read().decode()).get("error", {}).get("message", "")
        except (ValueError, AttributeError):
            code = ""
        if code.startswith("USER_DISABLED"):
            raise AuthError("This account has been disabled. Please contact the store.")
        if code.startswith("TOO_MANY_ATTEMPTS_TRY_LATER"):
            raise AuthError("Too many failed attempts. Please wait a few minutes and try again.")
        if code.startswith(("PASSWORD_LOGIN_DISABLED", "OPERATION_NOT_ALLOWED")):
            raise AuthError("Email/Password sign-in is turned off in Firebase Console (Authentication > Sign-in method).")
        if code.startswith(("API_KEY_INVALID", "INVALID_API_KEY")) or "API key not valid" in code:
            raise AuthError("Sign-in is misconfigured (invalid FIREBASE_WEB_API_KEY).")
        return False  # wrong email/password
    except urllib.error.URLError:
        raise AuthError("Could not reach Firebase. Check your internet connection and try again.")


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
