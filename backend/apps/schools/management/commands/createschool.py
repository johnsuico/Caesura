"""Bootstrap the first director for a school (D32).

Public registration rejects the director role (D31) and the director-creation
API requires an already-signed-in director, so a brand-new deployment needs a
way to create the very first director:

    python manage.py createschool --name "Lincoln High School" \
        --username director1 --email director1@school.edu --password <pw> \
        [--first-name ...] [--last-name ...]

Idempotent: the School is get_or_create'd by name and the director by
username. An existing user is repaired (role=director, school attached) but
its password is never overwritten — the command warns instead.
"""

from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.schools.models import School


class Command(BaseCommand):
    help = "Create a school and its first director account (bootstrap)."

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True, help="School name (unique).")
        parser.add_argument("--username", required=True, help="Director username.")
        parser.add_argument("--email", required=True, help="Director email.")
        parser.add_argument("--password", required=True, help="Director password.")
        parser.add_argument("--first-name", default="", dest="first_name")
        parser.add_argument("--last-name", default="", dest="last_name")

    def handle(self, *args, **options):
        school, school_created = School.objects.get_or_create(name=options["name"])

        user, created = User.objects.get_or_create(
            username=options["username"],
            defaults={
                "email": options["email"],
                "first_name": options["first_name"],
                "last_name": options["last_name"],
                "role": User.Role.DIRECTOR,
                "school": school,
            },
        )
        if created:
            user.set_password(options["password"])
            user.save(update_fields=["password"])
        else:
            # Repair role/school, but never clobber an existing password.
            changed = False
            if user.role != User.Role.DIRECTOR:
                user.role = User.Role.DIRECTOR
                changed = True
            if user.school_id != school.pk:
                user.school = school
                changed = True
            if changed:
                user.save(update_fields=["role", "school"])
            self.stdout.write(
                self.style.WARNING(
                    f"User '{user.username}' already exists; kept the existing password "
                    f"(not overwritten)."
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"School '{school.name}' {'created' if school_created else 'already exists'}; "
                f"director '{user.username}' <{user.email}> "
                f"{'created' if created else 'already exists'} for that school."
            )
        )