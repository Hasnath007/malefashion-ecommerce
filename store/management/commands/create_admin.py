"""
Give an account the Admin (or Seller) role.

Usage:
    # Promote a user you already created in Firebase Console > Authentication:
    python manage.py create_admin --email admin@store.com --name "Store Admin"

    # Create a brand-new admin (asks for a password securely):
    python manage.py create_admin --email new@store.com --name "New Admin" --set-password

    # Seller role instead of admin:
    python manage.py create_admin --email seller@store.com --name "Seller" --role seller
"""
import getpass

from django.core.management.base import BaseCommand, CommandError

from store import auth_service, firebase_service


class Command(BaseCommand):
    help = "Create or promote an Admin/Seller account in Firebase Authentication + Firestore."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--name", default="")
        parser.add_argument("--role", choices=["admin", "seller"], default="admin")
        parser.add_argument("--set-password", action="store_true",
                            help="Ask for a (new) password. Required if the user does not exist yet.")

    def handle(self, *args, **options):
        if not firebase_service.is_firebase_connected():
            raise CommandError("Firebase is not connected. Check .env and FIREBASE_CREDENTIALS_PATH.")

        password = None
        if options["set_password"]:
            password = getpass.getpass("Password (min 8 characters): ")
            if len(password) < 8:
                raise CommandError("Password must be at least 8 characters.")
            if password != getpass.getpass("Confirm password: "):
                raise CommandError("Passwords do not match.")

        try:
            outcome = auth_service.save_admin(options["name"], options["email"], options["role"], password)
        except auth_service.AuthError as exc:
            raise CommandError(f"{exc} Re-run with --set-password.")

        self.stdout.write(self.style.SUCCESS(
            f"{outcome.title()}: {options['email'].strip().lower()} now has the '{options['role']}' role. "
            "Sign in at /admin-login/."
        ))
