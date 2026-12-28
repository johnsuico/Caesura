"""Seed a realistic, synthetic demo dataset (Phase 0).

Idempotent by default (get_or_create). Use --reset to first wipe demo data
(users with @demo.caesura emails and their linked Student records, plus the
demo school) so the reset-demo scripts always start from a clean slate.

Demo credentials (all password: caesura-demo):
    director@demo.caesura, assistant@demo.caesura,
    parent@demo.caesura, student@demo.caesura

Phase 1A adds inventory: 32 category-agnostic EquipmentItems, open and
returned Checkouts (dates are relative to ``timezone.now()`` so overdue
items stay overdue), and RepairTickets. All synthetic.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.inventory.models import Checkout, EquipmentItem, RepairTicket
from apps.schools.models import School, SchoolYear
from apps.students.models import Student

DEMO_PASSWORD = "caesura-demo"
DEMO_EMAIL_DOMAIN = "@demo.caesura"

DEMO_USERS = [
    # username, email, first, last, role
    ("director", "director@demo.caesura", "Dana", "Director", User.Role.DIRECTOR),
    ("assistant", "assistant@demo.caesura", "Alex", "Assistant", User.Role.ASSISTANT),
    ("parent", "parent@demo.caesura", "Pat", "Parent", User.Role.PARENT),
    ("student", "student@demo.caesura", "Sam", "Student", User.Role.STUDENT),
]

# first, last, grade, instrument, section
DEMO_STUDENTS = [
    ("Sam", "Student", 11, "Flute", "Woodwinds"),
    ("Maya", "Rivera", 12, "Flute", "Woodwinds"),
    ("Lena", "Kim", 10, "Clarinet", "Woodwinds"),
    ("Noah", "Okafor", 11, "Alto Saxophone", "Woodwinds"),
    ("Elena", "Vasquez", 9, "Tenor Saxophone", "Woodwinds"),
    ("Grace", "Holloway", 12, "Trumpet", "Brass"),
    ("Marcus", "Bell", 11, "Trumpet", "Brass"),
    ("Priya", "Nair", 10, "French Horn", "Brass"),
    ("Daniel", "Brooks", 12, "Trombone", "Brass"),
    ("Tomás", "Reyes", 11, "Euphonium", "Brass"),
    ("Hannah", "Frost", 9, "Tuba", "Brass"),
    ("Jasper", "Lindqvist", 12, "Snare Drum", "Percussion"),
    ("Omar", "Haddad", 11, "Tenor Drum", "Percussion"),
    ("Zoe", "Delgado", 10, "Bass Drum", "Percussion"),
    ("Ruth", "Adeyemi", 12, "Front Ensemble", "Front Ensemble"),
    ("Iris", "Tanaka", 10, "Color Guard", "Colorguard"),
    ("Cole", "Winters", 11, "Color Guard", "Colorguard"),
    ("Nadia", "Petrov", 9, "Flag", "Colorguard"),
]


def current_start_year():
    today = timezone.localdate()
    # School years start in late summer; before August we are in the year
    # that started last fall.
    return today.year if today.month >= 8 else today.year - 1


class Command(BaseCommand):
    help = "Seed synthetic demo data (school, school year, users, students)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing demo data before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            # Inventory first: Checkout.checked_out_by is PROTECT, so demo
            # users cannot be deleted while open/returned checkouts exist.
            demo_school_qs = School.objects.filter(short_name="RIVERBEND")
            Checkout.objects.filter(equipment_item__school__in=demo_school_qs).delete()
            RepairTicket.objects.filter(equipment_item__school__in=demo_school_qs).delete()
            EquipmentItem.objects.filter(school__in=demo_school_qs).delete()
            deleted_users, _ = User.objects.filter(email__endswith=DEMO_EMAIL_DOMAIN).delete()
            self.stdout.write(f"Reset: removed {deleted_users} demo user(s).")
            # Student records tied to the demo school go too (their linked
            # users were just deleted; unlink first via cascade-safe delete).
            Student.objects.filter(school__short_name="RIVERBEND").delete()
            School.objects.filter(short_name="RIVERBEND").delete()

        school, _ = School.objects.get_or_create(
            short_name="RIVERBEND",
            defaults={
                "name": "Riverbend High School",
                "city": "Riverbend",
                "state": "TX",
                "zip_code": "75001",
                "contact_email": "band@riverbend.edu",
                "contact_phone": "(555) 010-0100",
            },
        )

        start_year = current_start_year()
        school_year, _ = SchoolYear.objects.get_or_create(
            school=school,
            start_year=start_year,
            defaults={"is_current": True},
        )
        if not school_year.is_current:
            school_year.is_current = True
            school_year.save()

        users = {}
        for username, email, first, last, role in DEMO_USERS:
            user, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": username,
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "school": school,
                },
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            users[username] = user
            self.stdout.write(f"  user {email} ({role}) {'created' if created else 'exists'}")

        student_user = users["student"]
        for first, last, grade, instrument, section in DEMO_STUDENTS:
            defaults = {
                "school": school,
                "grade": grade,
                "instrument": instrument,
                "section": section,
            }
            student, created = Student.objects.get_or_create(
                first_name=first,
                last_name=last,
                school=school,
                defaults=defaults,
            )
            if first == "Sam" and last == "Student" and student.user_id != student_user.id:
                student.user = student_user
                student.save()
            self.stdout.write(
                f"  student {first} {last} (gr {grade}, {instrument}) {'created' if created else 'exists'}"
            )

        self._seed_inventory(school, users["director"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo seed complete: {school.name} ({school_year.label}), "
                f"{User.objects.filter(email__endswith=DEMO_EMAIL_DOMAIN).count()} users, "
                f"{Student.objects.filter(school=school).count()} students, "
                f"{EquipmentItem.objects.filter(school=school).count()} equipment items, "
                f"{Checkout.objects.filter(equipment_item__school=school).count()} checkouts, "
                f"{RepairTicket.objects.filter(equipment_item__school=school).count()} repair tickets. "
                f"Password for all demo accounts: {DEMO_PASSWORD}"
            )
        )

    def _seed_inventory(self, school, director):
        """Idempotent: get_or_create by serial; skip checkouts/tickets that exist."""
        # name, category, item_type, serial, condition, location, value
        demo_items = [
            ("Yamaha Custom Flute YFL-677", "instrument", "Flute", "FL-001", "excellent", "Band Room, Cabinet 1", "1800.00"),
            ("Pearl Quantz Flute PQR-200", "instrument", "Flute", "FL-002", "good", "Band Room, Cabinet 1", "950.00"),
            ("Buffet Evette Clarinet", "instrument", "Clarinet", "CL-001", "good", "Band Room, Cabinet 2", "750.00"),
            ("Conn 14M Clarinet", "instrument", "Clarinet", "CL-002", "fair", "Band Room, Cabinet 2", "400.00"),
            ("Selmer Alto Saxophone", "instrument", "Alto Saxophone", "AS-001", "excellent", "Band Room, Cabinet 3", "2200.00"),
            ("Yamaha Tenor Saxophone YTS-23", "instrument", "Tenor Saxophone", "TS-001", "good", "Band Room, Cabinet 3", "1900.00"),
            ("Bach Stradivarius 37 Trumpet", "instrument", "Trumpet", "TR-001", "excellent", "Band Room, Cabinet 4", "2400.00"),
            ("Yamaha YTR-2335 Trumpet", "instrument", "Trumpet", "TR-002", "good", "Band Room, Cabinet 4", "1350.00"),
            ("Yamaha YTR-2335 Trumpet", "instrument", "Trumpet", "TR-003", "fair", "Band Room, Cabinet 4", "1200.00"),
            ("Conn 6H French Horn", "instrument", "French Horn", "HN-001", "good", "Band Room, Cabinet 5", "2100.00"),
            ("Conn 6P Trombone", "instrument", "Trombone", "TB-001", "good", "Band Room, Cabinet 5", "1700.00"),
            ("Yamaha YEP-321 Euphonium", "instrument", "Euphonium", "EU-001", "excellent", "Band Room, Cabinet 6", "3200.00"),
            ("King 2350 Tuba", "instrument", "Tuba", "TUBA-001", "good", "Band Room, Cabinet 6", "4800.00"),
            ("Pearl Snare Drum", "instrument", "Snare Drum", "SD-001", "excellent", "Percussion Cage", "1100.00"),
            ("Yamaha Tenor Drum Set", "instrument", "Tenor Drum", "TD-001", "good", "Percussion Cage", "2600.00"),
            ("Ludwig Bass Drum", "instrument", "Bass Drum", "BD-001", "fair", "Percussion Cage", "1400.00"),
            ("Yamaha Cymbals", "instrument", "Cymbals", "CY-001", "good", "Percussion Cage", "850.00"),
            ("Uniform Set - Size M", "uniform", "Uniform Set", "UN-001", "good", "Uniform Rack A", "450.00"),
            ("Uniform Set - Size L", "uniform", "Uniform Set", "UN-002", "good", "Uniform Rack A", "450.00"),
            ("Shako - Size M", "uniform", "Shako", "UN-003", "good", "Uniform Rack B", "180.00"),
            ("Shako - Size L", "uniform", "Shako", "UN-004", "fair", "Uniform Rack B", "180.00"),
            ("Plume - White", "uniform", "Plume", "UN-005", "fair", "Uniform Rack B", "25.00"),
            ("Guard Jacket - Size S", "uniform", "Guard Jacket", "UN-006", "good", "Uniform Rack C", "275.00"),
            ("Flag - 8 ft", "prop", "Flag", "PR-001", "good", "Prop Cage", "220.00"),
            ("Rifle - Regulation", "prop", "Rifle", "PR-002", "excellent", "Prop Cage", "380.00"),
            ("Saber - Regulation", "prop", "Saber", "PR-003", "good", "Prop Cage", "150.00"),
            ("Banner - Riverbend HS", "prop", "Banner", "PR-004", "fair", "Prop Cage", "900.00"),
            ("Marimba - 4.3 Octave", "pit_equipment", "Marimba", "PIT-001", "excellent", "Pit Cage", "12000.00"),
            ("Vibraphone", "pit_equipment", "Vibraphone", "PIT-002", "good", "Pit Cage", "9800.00"),
            ("Xylophone", "pit_equipment", "Xylophone", "PIT-003", "fair", "Pit Cage", "4200.00"),
            ("Pit Keyboard", "pit_equipment", "Keyboard", "PIT-004", "good", "Pit Cage", "2800.00"),
            ("Bass Drum - Pit", "pit_equipment", "Bass Drum", "PIT-005", "good", "Pit Cage", "1600.00"),
        ]
        items = {}
        for name, category, item_type, serial, condition, location, value in demo_items:
            item, created = EquipmentItem.objects.get_or_create(
                school=school,
                serial_number=serial,
                defaults={
                    "name": name,
                    "category": category,
                    "item_type": item_type,
                    "condition": condition,
                    "storage_location": location,
                    "value": value,
                },
            )
            items[serial] = item
            if created:
                self.stdout.write(f"  equipment {name} ({serial})")

        students_by_name = {
            (s.first_name, s.last_name): s for s in Student.objects.filter(school=school)
        }

        now = timezone.now()
        # serial, student name, days out, due-back offset in days (negative = overdue)
        open_checkouts = [
            ("FL-001", ("Maya", "Rivera"), 12, -3),
            ("CL-001", ("Lena", "Kim"), 8, -1),
            ("TR-001", ("Grace", "Holloway"), 5, 3),
            ("TR-002", ("Marcus", "Bell"), 9, -2),
            ("UN-001", ("Sam", "Student"), 4, 10),
            ("PR-001", ("Iris", "Tanaka"), 6, 4),
            ("PR-002", ("Cole", "Winters"), 10, -4),
            ("PIT-003", ("Ruth", "Adeyemi"), 7, 2),
            ("EU-001", ("Tomás", "Reyes"), 3, 14),
            ("TB-001", ("Daniel", "Brooks"), 11, 1),
        ]
        for serial, student_name, days_out, due_offset in open_checkouts:
            item, student = items[serial], students_by_name[student_name]
            if Checkout.objects.filter(equipment_item=item, returned_at__isnull=True).exists():
                continue
            Checkout.objects.create(
                equipment_item=item,
                checked_out_to=student,
                checked_out_by=director,
                checked_out_at=now - timedelta(days=days_out),
                due_back=now + timedelta(days=due_offset),
            )
            self.stdout.write(f"  checkout {item.name} -> {student} (due {due_offset:+d}d)")

        # serial, student name, days out, days ago returned, condition_in
        returned_checkouts = [
            ("HN-001", ("Priya", "Nair"), 20, 5, "fair"),
            ("BD-001", ("Zoe", "Delgado"), 15, 2, "good"),
            ("UN-003", ("Hannah", "Frost"), 18, 8, "fair"),
        ]
        for serial, student_name, days_out, returned_ago, condition_in in returned_checkouts:
            item, student = items[serial], students_by_name[student_name]
            if Checkout.objects.filter(
                equipment_item=item, checked_out_to=student, returned_at__isnull=False
            ).exists():
                continue
            Checkout.objects.create(
                equipment_item=item,
                checked_out_to=student,
                checked_out_by=director,
                checked_out_at=now - timedelta(days=days_out),
                due_back=now - timedelta(days=returned_ago + 3),
                returned_at=now - timedelta(days=returned_ago),
                checked_in_by=director,
                condition_in=condition_in,
            )

        # serial, issue, status, priority, cost, days ago reported, expected return offset
        repair_tickets = [
            ("AS-001", "Sticky low C key", "open", "normal", None, 2, None),
            ("TR-003", "Valve 2 sticking", "in_progress", "high", "85.00", 4, 5),
            ("CY-001", "Cracked cymbal", "resolved", "normal", "120.00", 12, None),
        ]
        for serial, issue, status, priority, cost, reported_ago, return_offset in repair_tickets:
            item = items[serial]
            if RepairTicket.objects.filter(equipment_item=item, issue=issue).exists():
                continue
            RepairTicket.objects.create(
                equipment_item=item,
                reported_by=director,
                issue=issue,
                status=status,
                priority=priority,
                cost=cost,
                reported_at=now - timedelta(days=reported_ago),
                expected_return_date=(
                    (now + timedelta(days=return_offset)).date() if return_offset is not None else None
                ),
            )
