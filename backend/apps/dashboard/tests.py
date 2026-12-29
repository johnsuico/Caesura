from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.announcements.models import Announcement
from apps.events.models import Event
from apps.fees.models import FeeCategory, Payment, StudentFee
from apps.inventory.models import Checkout, EquipmentItem, RepairTicket
from apps.schools.models import School, SchoolYear
from apps.students.models import Student, StudentGuardian

User = get_user_model()


class DashboardAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
        self.prev_year = SchoolYear.objects.create(school=self.school, start_year=2024)
        self.director = User.objects.create_user(
            username="dir",
            email="dir@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.DIRECTOR,
            school=self.school,
        )
        self.parent = User.objects.create_user(
            username="parent",
            email="parent@test.local",
            password="pw12345678",
            first_name="Pat",
            last_name="Guardian",
            role=User.Role.PARENT,
            school=self.school,
        )
        self.student_user = User.objects.create_user(
            username="sam",
            email="sam@test.local",
            password="pw12345678",
            first_name="Sam",
            last_name="Student",
            role=User.Role.STUDENT,
            school=self.school,
        )
        self.sam = Student.objects.create(
            school=self.school,
            user=self.student_user,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.grace = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )
        StudentGuardian.objects.create(
            student=self.sam, user=self.parent, name="Pat Guardian", is_primary=True
        )
        now = timezone.now()
        # Midday today (local time) so the event is inside today's window
        # no matter what hour the test runs.
        today_noon = timezone.localtime(now).replace(hour=12, minute=0, second=0, microsecond=0)
        self.today_event = Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Today Rehearsal",
            event_type=Event.Type.REHEARSAL,
            starts_at=today_noon,
            call_time=today_noon.replace(hour=11, minute=30),
        )
        Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Yesterday Rehearsal",
            event_type=Event.Type.REHEARSAL,
            starts_at=now - timedelta(days=1),
        )
        self.upcoming_game = Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Game vs. East High",
            event_type=Event.Type.GAME,
            starts_at=now + timedelta(days=3),
            call_time=now + timedelta(days=3, hours=-2),
        )
        Event.objects.create(
            school=self.school,
            school_year=self.year,
            title="Future Rehearsal",
            event_type=Event.Type.REHEARSAL,
            starts_at=now + timedelta(days=2),
        )
        self.flute = EquipmentItem.objects.create(
            school=self.school, name="Flute", category=EquipmentItem.Category.INSTRUMENT
        )
        self.trumpet = EquipmentItem.objects.create(
            school=self.school, name="Trumpet", category=EquipmentItem.Category.INSTRUMENT
        )
        Checkout.objects.create(
            equipment_item=self.flute,
            checked_out_to=self.sam,
            checked_out_by=self.director,
            checked_out_at=now - timedelta(days=5),
            due_back=now - timedelta(days=1),
        )
        Checkout.objects.create(
            equipment_item=self.trumpet,
            checked_out_to=self.grace,
            checked_out_by=self.director,
            checked_out_at=now - timedelta(days=5),
            due_back=now - timedelta(days=1),
        )
        RepairTicket.objects.create(
            equipment_item=self.trumpet,
            reported_by=self.director,
            issue="Sticky valve",
            description="Second valve sticking.",
            status=RepairTicket.Status.OPEN,
        )
        RepairTicket.objects.create(
            equipment_item=self.flute,
            reported_by=self.director,
            issue="Dented key",
            description="Fixed.",
            status=RepairTicket.Status.RESOLVED,
        )
        category = FeeCategory.objects.create(school=self.school, name="Band Dues")
        sam_fee = StudentFee.objects.create(
            student=self.sam, category=category, school_year=self.year, amount=Decimal("100.00")
        )
        Payment.objects.create(student_fee=sam_fee, amount=Decimal("40.00"), method=Payment.Method.CASH)
        StudentFee.objects.create(
            student=self.grace, category=category, school_year=self.year, amount=Decimal("50.00")
        )
        StudentFee.objects.create(
            student=self.sam, category=category, school_year=self.prev_year, amount=Decimal("999.00")
        )
        Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Welcome",
            body="Hello everyone.",
            audience_type=Announcement.Audience.ALL,
            is_pinned=True,
        )
        Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Seniors Only",
            body="Grade 12 news.",
            audience_type=Announcement.Audience.GRADE,
            audience_target="12",
        )
        Announcement.objects.create(
            school=self.school,
            author=self.director,
            title="Expired Post",
            body="Old news.",
            audience_type=Announcement.Audience.ALL,
            published_at=now - timedelta(days=60),
            expires_at=now - timedelta(days=1),
        )

    def get_dashboard(self, user):
        self.client.force_authenticate(user=user)
        return self.client.get("/api/dashboard/")

    def test_unauthenticated_rejected(self):
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 401)

    def test_director_sees_everything(self):
        resp = self.get_dashboard(self.director)
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        self.assertEqual(data["school"]["name"], "Test High")
        self.assertEqual(data["school_year"]["label"], "2025-26")
        self.assertEqual([e["title"] for e in data["today"]["events"]], ["Today Rehearsal"])
        self.assertEqual([e["title"] for e in data["upcoming_games"]], ["Game vs. East High"])
        self.assertEqual(data["overdue_checkouts"]["count"], 2)
        self.assertEqual(data["pending_repairs"]["count"], 1)
        fees = data["fees_outstanding"]
        self.assertEqual(fees["totals"]["assessed"], Decimal("150.00"))
        self.assertEqual(fees["totals"]["paid"], Decimal("40.00"))
        self.assertEqual(fees["totals"]["balance"], Decimal("110.00"))
        self.assertEqual(fees["by_status"], {"paid": 0, "partial": 1, "unpaid": 1})
        # Staff see scheduled/expired posts too, in feed order (pinned first).
        self.assertEqual(
            [a["title"] for a in data["recent_announcements"]],
            ["Welcome", "Expired Post", "Seniors Only"],
        )

    def test_parent_scoped_to_linked_children(self):
        resp = self.get_dashboard(self.parent)
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        self.assertEqual(data["overdue_checkouts"]["count"], 1)
        self.assertEqual(data["overdue_checkouts"]["items"][0]["student_full_name"], "Sam Student")
        fees = data["fees_outstanding"]
        self.assertEqual(fees["totals"]["assessed"], Decimal("100.00"))
        self.assertEqual(fees["totals"]["balance"], Decimal("60.00"))
        self.assertEqual(fees["by_status"], {"paid": 0, "partial": 1, "unpaid": 0})
        self.assertEqual([a["title"] for a in data["recent_announcements"]], ["Welcome"])

    def test_student_scoped_to_self(self):
        resp = self.get_dashboard(self.student_user)
        self.assertEqual(resp.status_code, 200)
        data = resp.data
        self.assertEqual(data["overdue_checkouts"]["count"], 1)
        self.assertEqual(data["overdue_checkouts"]["items"][0]["student_full_name"], "Sam Student")
        self.assertEqual(data["fees_outstanding"]["totals"]["assessed"], Decimal("100.00"))
        self.assertEqual([a["title"] for a in data["recent_announcements"]], ["Welcome"])

    def test_no_current_school_year_gives_null_fees(self):
        SchoolYear.objects.filter(pk=self.year.pk).update(is_current=False)
        resp = self.get_dashboard(self.director)
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.data["school_year"])
        self.assertIsNone(resp.data["fees_outstanding"])
