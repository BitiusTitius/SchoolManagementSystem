
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.contrib.auth import get_user_model
from getpass import getpass

from school.models import AdminProfile


User = get_user_model()


class Command(BaseCommand):
    help = "Create an administrator account."

    def handle(self, *args, **options):
        self.stdout.write("Create the first administrator account\n")

        first_name = input("First name: ").strip()
        last_name = input("Last name: ").strip()
        email = input("Email: ").strip()
        admin_number = input("Admin number (10 characters): ").strip()

        if not all([first_name, last_name, email, admin_number]):
            raise CommandError("All fields are required.")

        if len(admin_number) != 10:
            raise CommandError("Admin number must be exactly 10 characters.")

        if User.objects.filter(email=email).exists():
            raise CommandError("This email address is already registered.")

        if AdminProfile.objects.filter(admin_number=admin_number).exists():
            raise CommandError("This admin number is already registered.")

        password = getpass("Password: ")
        password_confirm = getpass("Confirm password: ")

        if password != password_confirm:
            raise CommandError("Passwords do not match.")

        if len(password) < 8:
            raise CommandError("Password must contain at least 8 characters.")

        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    first_name=first_name,
                    last_name=last_name,
                    gender="X",
                    is_active=True,
                    is_staff=True,
                )

                AdminProfile.objects.create(
                    user=user,
                    admin_number=admin_number,
                )

        except Exception as exc:
            raise CommandError(f"Could not create administrator: {exc}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Administrator {first_name} {last_name} created successfully."
            )
        )
