"""Seed a realistic, synthetic demo dataset (Phase 0).

Idempotent by default (get_or_create). Use --reset to first wipe demo data
(users with @demo.caesura-core emails and their linked Student records, plus the
demo school) so the reset-demo scripts always start from a clean slate.

Demo credentials (all password: caesura-core-demo):
    director@demo.caesura-core, assistant@demo.caesura-core,
    parent@demo.caesura-core, student@demo.caesura-core

Phase 1A adds inventory: 32 category-agnostic EquipmentItems, open and
returned Checkouts (dates are relative to ``timezone.now()`` so overdue
items stay overdue), and RepairTickets. All synthetic.

Phase 1B Slice 2 adds events (past and upcoming, dates relative to
``timezone.now()``) with attendance marks, including one prior-year game
to show that summaries are year-scoped.
"""

from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.announcements.models import Announcement
from apps.ensembles.models import Ensemble, Section, StudentEnsemble
from apps.events.models import AttendanceRecord, Event
from apps.fees.models import FeeCategory, Payment, StudentFee
from apps.inventory.models import Checkout, EquipmentItem, RepairTicket
from apps.music.models import MusicPart, MusicSelection, Setlist, SetlistItem
from apps.schools.models import School, SchoolYear
from apps.students.models import Student, StudentGuardian

DEMO_PASSWORD = "caesura-core-demo"
DEMO_EMAIL_DOMAIN = "@demo.caesura-core"
# Pre-rename domain, kept so `--reset` still wipes demo users seeded
# before the Caesura -> Caesura Core rename.
LEGACY_DEMO_EMAIL_DOMAINS = ("@demo.caesura",)

DEMO_USERS = [
    # username, email, first, last, role
    ("director", "director@demo.caesura-core", "Dana", "Director", User.Role.DIRECTOR),
    ("assistant", "assistant@demo.caesura-core", "Alex", "Assistant", User.Role.ASSISTANT),
    ("parent", "parent@demo.caesura-core", "Pat", "Parent", User.Role.PARENT),
    ("student", "student@demo.caesura-core", "Sam", "Student", User.Role.STUDENT),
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
            demo_email_q = Q(email__endswith=DEMO_EMAIL_DOMAIN)
            for legacy_domain in LEGACY_DEMO_EMAIL_DOMAINS:
                demo_email_q |= Q(email__endswith=legacy_domain)
            deleted_users, _ = User.objects.filter(demo_email_q).delete()
            self.stdout.write(f"Reset: removed {deleted_users} demo user(s).")
            # Music: SetlistItem.selection is PROTECT, so setlists and
            # parts must go before the school deletion below.
            SetlistItem.objects.filter(setlist__school__in=demo_school_qs).delete()
            Setlist.objects.filter(school__in=demo_school_qs).delete()
            MusicPart.objects.filter(selection__school__in=demo_school_qs).delete()
            MusicSelection.objects.filter(school__in=demo_school_qs).delete()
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
            # Always (re)set the demo password (D30): an existing user can
            # carry a stale hash from an earlier seed run or a password/domain
            # change, so repair it on every run instead of only on creation.
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
            users[username] = user
            self.stdout.write(f"  user {email} ({role}) {'created' if created else 'exists'}")

        student_user = users["student"]
        students_by_name = {}
        for index, (first, last, grade, instrument, section) in enumerate(DEMO_STUDENTS):
            today = timezone.localdate()
            defaults = {
                "school": school,
                "grade": grade,
                "instrument": instrument,
                "section": section,
                "email": f"{first.lower()}.{last.lower()}@students.demo.caesura-core",
                "phone": f"(555) 010-{1000 + index:04d}",
                "date_of_birth": date(today.year - (14 + (grade - 9)), 1, 15),
                "emergency_contact_name": "Pat Parent",
                "emergency_contact_phone": "(555) 010-0199",
            }
            student, created = Student.objects.get_or_create(
                first_name=first,
                last_name=last,
                school=school,
                defaults=defaults,
            )
            students_by_name[(first, last)] = student
            if first == "Sam" and last == "Student" and student.user_id != student_user.id:
                student.user = student_user
                student.save()
            self.stdout.write(
                f"  student {first} {last} (gr {grade}, {instrument}) {'created' if created else 'exists'}"
            )

        self._seed_ensembles(school, school_year, students_by_name)
        self._seed_guardians(users["parent"], students_by_name)

        self._seed_events(school, school_year, students_by_name, users["director"])
        self._seed_music(school)
        self._seed_announcements(school, users["director"])
        self._seed_fees(school, school_year, students_by_name, users["director"])
        self._seed_inventory(school, users["director"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo seed complete: {school.name} ({school_year.label}), "
                f"{User.objects.filter(email__endswith=DEMO_EMAIL_DOMAIN).count()} users, "
                f"{Student.objects.filter(school=school).count()} students, "
                f"{EquipmentItem.objects.filter(school=school).count()} equipment items, "
                f"{Checkout.objects.filter(equipment_item__school=school).count()} checkouts, "
                f"{RepairTicket.objects.filter(equipment_item__school=school).count()} repair tickets, "
                f"{Event.objects.filter(school=school).count()} events, "
                f"{AttendanceRecord.objects.filter(event__school=school).count()} attendance records, "
                f"{MusicSelection.objects.filter(school=school).count()} music selections, "
                f"{Setlist.objects.filter(school=school).count()} setlists, "
                f"{Announcement.objects.filter(school=school).count()} announcements, "
                f"{StudentFee.objects.filter(student__school=school).count()} student fees, "
                f"{Payment.objects.filter(student_fee__student__school=school).count()} payments. "
                f"Password for all demo accounts: {DEMO_PASSWORD}"
            )
        )

    def _seed_ensembles(self, school, school_year, students_by_name):
        section_names = [
            "Woodwinds", "Brass", "Percussion", "Front Ensemble", "Colorguard", "Drumline", "Other",
        ]
        sections = {}
        for name in section_names:
            section, _ = Section.objects.get_or_create(school=school, name=name)
            sections[name] = section
        # (name, primary section name or None)
        ensemble_defs = [
            ("Marching Band", None),
            ("Concert Band", None),
            ("Jazz Band", None),
            ("Colorguard", "Colorguard"),
            ("Drumline", "Drumline"),
            ("Front Ensemble", "Front Ensemble"),
        ]
        ensembles = {}
        for name, primary in ensemble_defs:
            ensemble, _ = Ensemble.objects.get_or_create(
                school=school, name=name,
                defaults={"section": sections[primary] if primary else None},
            )
            ensembles[name] = ensemble
        # Prior school year: a separate SchoolYear row. Memberships are
        # keyed by year, so seeding last year's rows must never overwrite
        # this year's (SPEC 8 / DECISIONS D16).
        prev_year, _ = SchoolYear.objects.get_or_create(
            school=school, start_year=school_year.start_year - 1, defaults={"is_current": False}
        )
        for student in students_by_name.values():
            section = sections.get(student.section)
            StudentEnsemble.objects.get_or_create(
                student=student, ensemble=ensembles["Marching Band"], school_year=school_year,
                defaults={"section": section},
            )
            StudentEnsemble.objects.get_or_create(
                student=student, ensemble=ensembles["Marching Band"], school_year=prev_year,
                defaults={"section": section},
            )
            if student.grade >= 10:
                StudentEnsemble.objects.get_or_create(
                    student=student, ensemble=ensembles["Concert Band"], school_year=school_year
                )
        self.stdout.write(
            f"  ensembles: {len(ensembles)} ensembles, {len(sections)} sections, "
            f"{StudentEnsemble.objects.filter(ensemble__school=school).count()} memberships"
        )

    def _seed_guardians(self, parent_user, students_by_name):
        # The demo parent account is linked to two children, so signing in
        # as parent@demo.caesura-core shows only those students and their checkouts.
        for key in (("Sam", "Student"), ("Maya", "Rivera")):
            student = students_by_name.get(key)
            if student is None:
                continue
            StudentGuardian.objects.get_or_create(
                student=student, user=parent_user,
                defaults={
                    "name": "Pat Parent", "relationship": StudentGuardian.Relationship.GUARDIAN,
                    "email": parent_user.email, "phone": "(555) 010-0199", "is_primary": True,
                },
            )
        # Free-text contacts have no login account.
        lena = students_by_name.get(("Lena", "Kim"))
        if lena is not None:
            StudentGuardian.objects.get_or_create(
                student=lena, name="Jae Kim",
                defaults={
                    "relationship": StudentGuardian.Relationship.MOTHER,
                    "email": "jae.kim@example.com", "phone": "(555) 010-0142", "is_primary": True,
                },
            )
        self.stdout.write(
            f"  guardians: {StudentGuardian.objects.filter(student__school=parent_user.school).count()} contacts"
        )

    def _seed_events(self, school, school_year, students_by_name, director):
        """Events + attendance. Keyed by (school, school_year, title) so
        re-running the seed on a different day does not duplicate rows;
        dates are relative to now() so the past/upcoming split stays
        realistic. A prior-year game shows summaries are year-scoped."""
        now = timezone.now()
        prev_year, _ = SchoolYear.objects.get_or_create(
            school=school, start_year=school_year.start_year - 1, defaults={"is_current": False}
        )

        def at(days, hour, minute=0):
            return (now + timedelta(days=days)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )

        # title, type, days offset, start (h, m), end (h, m), call (h, m) or
        # None, location, requires_uniform, notes, travel_notes
        event_defs = [
            ("Fall Kickoff Rehearsal", "rehearsal", -14, (15, 0), (17, 0), None,
             "Band Room", False, "First full-ensemble rehearsal of the season.", ""),
            ("Game vs. Northview", "game", -7, (19, 0), (21, 0), (17, 30),
             "Riverbend Stadium", True, "Uniform check at call time.", ""),
            ("Regional Marching Competition", "competition", -3, (9, 0), (15, 0), (7, 0),
             "Metro Field", True, "Bring water bottles and sunscreen.", ""),
            ("Home Game vs. East High", "game", 3, (19, 0), (21, 0), (17, 30),
             "Riverbend Stadium", True, "Homecoming - bring extra spirit gear.", ""),
            ("State Qualifier Travel", "travel", 6, (7, 0), (18, 0), (6, 0),
             "State Stadium", True, "Pack a lunch and a change of clothes.",
             "Bus departs the Band Room at 06:00 sharp."),
            ("Monday Rehearsal", "rehearsal", 7, (15, 0), (17, 0), None,
             "Band Room", False, "Work on the closer sequence.", ""),
        ]
        past_events = []
        for title, event_type, days, start, end, call, location, uniform, notes, travel_notes in event_defs:
            event, _ = Event.objects.get_or_create(
                school=school, school_year=school_year, title=title,
                defaults={
                    "event_type": event_type,
                    "starts_at": at(days, start[0], start[1]),
                    "ends_at": at(days, end[0], end[1]),
                    "call_time": at(days, call[0], call[1]) if call else None,
                    "location": location,
                    "requires_uniform": uniform,
                    "notes": notes,
                    "travel_notes": travel_notes,
                },
            )
            if days < 0:
                past_events.append(event)

        prev_event, _ = Event.objects.get_or_create(
            school=school, school_year=prev_year, title="Last Season Home Game",
            defaults={
                "event_type": "game",
                "starts_at": at(-200, 19, 0),
                "ends_at": at(-200, 21, 0),
                "call_time": at(-200, 17, 30),
                "location": "Riverbend Stadium",
                "requires_uniform": True,
            },
        )

        # Deterministic status cycle so every past event has a full roster
        # with a realistic mix (mostly present, some tardy/excused/absent).
        status_cycle = [
            "present", "present", "present", "present", "present",
            "tardy", "excused", "present", "absent", "present", "no_call",
        ]
        students = list(students_by_name.values())
        for offset, event in enumerate([*past_events, prev_event]):
            for index, student in enumerate(students):
                AttendanceRecord.objects.update_or_create(
                    event=event, student=student,
                    defaults={
                        "status": status_cycle[(index + offset) % len(status_cycle)],
                        "recorded_by": director,
                    },
                )
        self.stdout.write(
            f"  events: {Event.objects.filter(school=school).count()} events, "
            f"{AttendanceRecord.objects.filter(event__school=school).count()} attendance records"
        )

    def _seed_music(self, school):
        """Music library catalog + setlists for the seeded events.
        Keyed on (school, title) for selections, (selection, instrument)
        for parts, (event, title) for setlists, (setlist, selection) for
        items, so re-runs stay idempotent."""
        # title, composer, arranger, grade, duration_seconds, publisher, shelf
        selection_defs = [
            ("Crimson Tide", "Martha Shaw", "", Decimal("4.0"), 372, "C. Alan Hansen", "Shelf A-3"),
            ("Riverbend Fanfare", "Local Band", "", Decimal("2.0"), 138, "Riverbend HS", "Shelf B-1"),
            ("Steel & Silver", "Brian Schmidt", "", Decimal("4.5"), 421, "Row-Loff Productions", "Shelf A-5"),
            ("Front Ensemble Feature", "Chris Brubaker", "", Decimal("3.5"), 286, "J.W. Pepper", "Pit cart 2"),
            ("Guard Spotlight", "Lesley B. Baker", "", Decimal("3.0"), 204, "Hal Leonard", "Guard closet"),
            ("State Qualifier Finale", "Michael Allen", "", Decimal("5.0"), 488, "C. Alan Hansen", "Shelf A-1"),
        ]
        selections = {}
        for title, composer, arranger, grade, duration, publisher, shelf in selection_defs:
            selection, _ = MusicSelection.objects.get_or_create(
                school=school,
                title=title,
                defaults={
                    "composer": composer,
                    "arranger": arranger,
                    "grade_level": grade,
                    "duration_seconds": duration,
                    "publisher": publisher,
                    "storage_location": shelf,
                },
            )
            selections[title] = selection

        # (selection title, instrument, copies, location)
        part_defs = [
            ("Crimson Tide", "Flute", 22, "Shelf A-3"),
            ("Crimson Tide", "Clarinet", 14, "Shelf A-3"),
            ("Crimson Tide", "Trumpet", 12, "Shelf A-3"),
            ("Crimson Tide", "Trombone", 8, "Shelf A-3"),
            ("Crimson Tide", "Snare Drum", 6, "Percussion rack"),
            ("Crimson Tide", "Front Ensemble", 4, "Pit cart 2"),
            ("Riverbend Fanfare", "Flute", 22, "Shelf B-1"),
            ("Riverbend Fanfare", "Trumpet", 12, "Shelf B-1"),
            ("Riverbend Fanfare", "Tuba", 3, "Shelf B-1"),
            ("Steel & Silver", "Alto Saxophone", 6, "Shelf A-5"),
            ("Steel & Silver", "Tenor Saxophone", 4, "Shelf A-5"),
            ("Steel & Silver", "Bass Drum", 3, "Percussion rack"),
            ("Steel & Silver", "Color Guard", 18, "Guard closet"),
            ("Front Ensemble Feature", "Marimba", 2, "Pit cart 2"),
            ("Front Ensemble Feature", "Vibraphone", 2, "Pit cart 2"),
            ("Front Ensemble Feature", "Pit Keyboard", 1, "Pit cart 2"),
            ("Guard Spotlight", "Color Guard", 18, "Guard closet"),
            ("State Qualifier Finale", "Flute", 22, "Shelf A-1"),
            ("State Qualifier Finale", "Trumpet", 12, "Shelf A-1"),
            ("State Qualifier Finale", "Snare Drum", 6, "Percussion rack"),
            ("State Qualifier Finale", "Front Ensemble", 4, "Pit cart 2"),
            ("State Qualifier Finale", "Color Guard", 18, "Guard closet"),
        ]
        for title, instrument, copies, location in part_defs:
            MusicPart.objects.get_or_create(
                selection=selections[title],
                instrument=instrument,
                defaults={"copies": copies, "location": location},
            )

        # (event title, setlist title, [selection titles in performance order])
        setlist_defs = [
            (
                "Home Game vs. East High",
                "Halftime Program",
                ["Riverbend Fanfare", "Crimson Tide", "Steel & Silver", "Guard Spotlight"],
            ),
            (
                "State Qualifier Travel",
                "Competition Program",
                ["Riverbend Fanfare", "Steel & Silver", "Front Ensemble Feature", "State Qualifier Finale"],
            ),
            (
                "Fall Kickoff Rehearsal",
                "Rehearsal Block",
                ["Crimson Tide", "Front Ensemble Feature"],
            ),
        ]
        for event_title, setlist_title, titles in setlist_defs:
            try:
                event = Event.objects.get(school=school, title=event_title)
            except Event.DoesNotExist:
                continue
            setlist, _ = Setlist.objects.get_or_create(
                school=school, event=event, title=setlist_title
            )
            for order, title in enumerate(titles, start=1):
                SetlistItem.objects.update_or_create(
                    setlist=setlist, selection=selections[title], defaults={"order": order}
                )
        self.stdout.write(
            f"  music: {MusicSelection.objects.filter(school=school).count()} selections, "
            f"{MusicPart.objects.filter(selection__school=school).count()} parts, "
            f"{Setlist.objects.filter(school=school).count()} setlists"
        )

    def _seed_announcements(self, school, director):
        """Announcement feed examples, one per audience type.
        Keyed on (school, title) so re-runs stay idempotent. Dates are
        relative to now so scheduled/expired examples keep working."""
        now = timezone.now()
        marching = Ensemble.objects.filter(school=school, name="Marching Band").first()
        # title, body, audience_type, audience_target, ensemble, pinned, published_at, expires_at
        defs = [
            (
                "Welcome to Marching Season",
                "Practice starts Monday at 6:30 AM. Bring water and sunscreen; uniforms will be fitted at the first rehearsal.",
                Announcement.Audience.ALL, "", None, True, None, None,
            ),
            (
                "Game Day: Friday vs. East High",
                "Call time is 5:00 PM at the stadium gate. Wear full uniform and bring your instrument. No late arrivals.",
                Announcement.Audience.ENSEMBLE, "", marching, True, None,
                now + timedelta(days=4),
            ),
            (
                "Senior Section: Regional Competition Reminder",
                "Seniors, please check in at the front gate by 8:00 AM on game day for the Regional Marching Competition.",
                Announcement.Audience.GRADE, "12", None, False, None, None,
            ),
            (
                "Brass: Extra Sectional Thursday",
                "Brass sectional moves to 4:30 PM Thursday in the band room. Bring your mutes.",
                Announcement.Audience.SECTION, "Brass", None, False, None, None,
            ),
            (
                "State Qualifier Travel Form Due",
                "Travel forms for the State Qualifier are due Friday. Turn them in to the director's office.",
                Announcement.Audience.ALL, "", None, False,
                now - timedelta(days=1), now + timedelta(days=6),
            ),
            (
                "Last Season Recap (archive)",
                "A look back at last season's highlights - kept for the archive.",
                Announcement.Audience.ALL, "", None, False,
                now - timedelta(days=60), now - timedelta(days=30),
            ),
        ]
        for title, body, audience, target, ensemble, pinned, published, expires in defs:
            Announcement.objects.update_or_create(
                school=school,
                title=title,
                defaults={
                    "author": director,
                    "body": body,
                    "audience_type": audience,
                    "audience_target": target,
                    "ensemble": ensemble,
                    "is_pinned": pinned,
                    "published_at": published,
                    "expires_at": expires,
                },
            )
        self.stdout.write(
            f"  announcements: {Announcement.objects.filter(school=school).count()} announcements"
        )

    def _seed_fees(self, school, school_year, students_by_name, director):
        """Fee categories, per-student assessments, and recorded payments.
        Keyed on (student, category, school_year) and (student_fee, amount,
        method) so re-runs stay idempotent across days. Balances/status are
        derived from payments (D20), so a mix of paid/partial/unpaid falls
        out of the deterministic payment pattern below."""
        today = timezone.localdate()
        # name, amount, due offset (days from today)
        category_defs = [
            ("Instrument Rental", Decimal("240.00"), 14),
            ("Uniform", Decimal("180.00"), 30),
            ("Competition Fees", Decimal("120.00"), 21),
            ("Misc", Decimal("35.00"), 7),
        ]
        categories = {}
        for name, _amount, _due in category_defs:
            category, _ = FeeCategory.objects.get_or_create(school=school, name=name)
            categories[name] = category

        students = list(students_by_name.values())
        methods = [Payment.Method.CASH, Payment.Method.CHECK, Payment.Method.CARD]
        for index, student in enumerate(students):
            for fee_index, (name, amount, due_offset) in enumerate(category_defs):
                if name == "Misc" and index % 2 != 0:
                    continue
                fee, _ = StudentFee.objects.get_or_create(
                    student=student,
                    category=categories[name],
                    school_year=school_year,
                    defaults={"amount": amount, "due_date": today + timedelta(days=due_offset)},
                )
                cycle = (index + fee_index) % 3
                if cycle == 0:  # fully paid
                    Payment.objects.get_or_create(
                        student_fee=fee,
                        amount=amount,
                        method=methods[index % len(methods)],
                        defaults={"paid_at": today - timedelta(days=10), "recorded_by": director},
                    )
                elif cycle == 1:  # partial: half (rounded to cents)
                    Payment.objects.get_or_create(
                        student_fee=fee,
                        amount=(amount / 2).quantize(Decimal("0.01")),
                        method=methods[(index + 1) % len(methods)],
                        defaults={"paid_at": today - timedelta(days=5), "recorded_by": director},
                    )
                # cycle == 2: unpaid - no payment recorded
        self.stdout.write(
            f"  fees: {FeeCategory.objects.filter(school=school).count()} categories, "
            f"{StudentFee.objects.filter(student__school=school).count()} student fees, "
            f"{Payment.objects.filter(student_fee__student__school=school).count()} payments"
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
