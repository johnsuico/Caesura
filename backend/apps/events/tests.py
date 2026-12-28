from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.schools.models import School, SchoolYear

User = get_user_model()


def make_event(**kwargs):
    from apps.events.models import Event

    defaults = {
        "title": "Morning Rehearsal",
        "event_type": "rehearsal",
        "starts_at": timezone.now() + timedelta(days=1),
        "requires_uniform": False,
    }
    defaults.update(kwargs)
    return Event.objects.create(**defaults)


class EventAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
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
        from apps.students.models import Student

        self.student = Student.objects.create(
            school=self.school,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.other_student = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )
        self.event = make_event(school=self.school, school_year=self.year)

    def test_director_can_create_event(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/events/",
            {
                "school": self.school.id,
                "school_year": self.year.id,
                "title": "Friday Game",
                "event_type": "game",
                "starts_at": (timezone.now() + timedelta(days=3)).isoformat(),
                "requires_uniform": True,
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)

    def test_parent_cannot_create_event(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/events/",
            {
                "school": self.school.id,
                "school_year": self.year.id,
                "title": "Friday Game",
                "event_type": "game",
                "starts_at": (timezone.now() + timedelta(days=3)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_call_time_after_start_rejected(self):
        self.client.force_authenticate(self.director)
        start = timezone.now() + timedelta(days=3)
        resp = self.client.post(
            "/api/events/",
            {
                "school": self.school.id,
                "school_year": self.year.id,
                "title": "Friday Game",
                "event_type": "game",
                "starts_at": start.isoformat(),
                "call_time": (start + timedelta(hours=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_event_upcoming_filter(self):
        make_event(
            school=self.school,
            school_year=self.year,
            title="Past Event",
            starts_at=timezone.now() - timedelta(days=2),
        )
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/events/?upcoming=1")
        titles = [e["title"] for e in resp.data["results"]]
        self.assertIn("Morning Rehearsal", titles)
        self.assertNotIn("Past Event", titles)


class AttendanceAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.year = SchoolYear.objects.create(school=self.school, start_year=2025, is_current=True)
        self.other_year = SchoolYear.objects.create(school=self.school, start_year=2024)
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
        from apps.students.models import Student, StudentGuardian

        self.student = Student.objects.create(
            school=self.school,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.other_student = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )
        StudentGuardian.objects.create(
            student=self.student,
            user=self.parent,
            name="Pat Guardian",
            relationship="mother",
            is_primary=True,
        )
        self.event = make_event(school=self.school, school_year=self.year)
        self.old_event = make_event(
            school=self.school,
            school_year=self.other_year,
            title="Last Year Game",
            event_type="game",
            starts_at=timezone.now() - timedelta(days=200),
        )

    def test_bulk_mark_creates_and_updates(self):
        self.client.force_authenticate(self.director)
        payload = {
            "event": self.event.id,
            "records": [
                {"student": self.student.id, "status": "present"},
                {"student": self.other_student.id, "status": "tardy"},
            ],
        }
        resp = self.client.post("/api/attendance/mark/", payload, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(len(resp.data), 2)
        payload["records"][0]["status"] = "absent"
        resp = self.client.post("/api/attendance/mark/", payload, format="json")
        self.assertEqual(resp.status_code, 200)
        from apps.events.models import AttendanceRecord

        self.assertEqual(AttendanceRecord.objects.count(), 2)
        self.assertEqual(AttendanceRecord.objects.get(student=self.student).status, "absent")

    def test_parent_cannot_mark(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/attendance/mark/",
            {
                "event": self.event.id,
                "records": [{"student": self.student.id, "status": "present"}],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 403)

    def test_parent_sees_only_linked_child(self):
        from apps.events.models import AttendanceRecord

        AttendanceRecord.objects.create(event=self.event, student=self.student, status="present")
        AttendanceRecord.objects.create(
            event=self.event, student=self.other_student, status="present"
        )
        self.client.force_authenticate(self.parent)
        resp = self.client.get("/api/attendance/")
        self.assertEqual(len(resp.data["results"]), 1)
        self.assertEqual(resp.data["results"][0]["student"], self.student.id)

    def test_summary_counts_by_student_and_section(self):
        from apps.events.models import AttendanceRecord

        AttendanceRecord.objects.create(event=self.event, student=self.student, status="present")
        AttendanceRecord.objects.create(
            event=self.event, student=self.other_student, status="tardy"
        )
        AttendanceRecord.objects.create(event=self.old_event, student=self.student, status="absent")
        self.client.force_authenticate(self.director)
        resp = self.client.get(f"/api/attendance/summary/?school_year={self.year.id}")
        self.assertEqual(resp.status_code, 200, resp.content)
        by_student = {r["student"]: r for r in resp.data["by_student"]}
        self.assertEqual(by_student[self.student.id]["present"], 1)
        self.assertEqual(by_student[self.student.id]["absent"], 0)  # last-year row excluded
        self.assertEqual(by_student[self.other_student.id]["tardy"], 1)
        sections = {r["section"]: r for r in resp.data["by_section"]}
        self.assertEqual(sections["Woodwinds"]["present"], 1)
        self.assertEqual(sections["Brass"]["tardy"], 1)

    def test_summary_requires_school_year(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/attendance/summary/")
        self.assertEqual(resp.status_code, 400)

    def test_summary_parent_scoped(self):
        from apps.events.models import AttendanceRecord

        AttendanceRecord.objects.create(event=self.event, student=self.student, status="present")
        AttendanceRecord.objects.create(
            event=self.event, student=self.other_student, status="present"
        )
        self.client.force_authenticate(self.parent)
        resp = self.client.get(f"/api/attendance/summary/?school_year={self.year.id}")
        self.assertEqual([r["student"] for r in resp.data["by_student"]], [self.student.id])
