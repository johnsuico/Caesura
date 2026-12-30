import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.schools.management.commands.seed_demo import (
    DEMO_EMAIL_DOMAIN,
    DEMO_PASSWORD,
    DEMO_STUDENTS,
)
from apps.students.models import Student

User = get_user_model()


class SchoolAPITests(APITestCase):
    def setUp(self):
        self.director = User.objects.create_user(
            username="dir",
            email="dir@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.DIRECTOR,
        )
        self.student = User.objects.create_user(
            username="stu",
            email="stu@test.local",
            password="pw12345678",
            first_name="Stu",
            last_name="Dent",
            role=User.Role.STUDENT,
        )

    def test_school_requires_auth(self):
        self.assertEqual(self.client.get("/api/schools/").status_code, 401)

    def test_director_can_create_school(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post("/api/schools/", {"name": "Test High"}, format="json")
        self.assertEqual(resp.status_code, 201)

    def test_student_cannot_create_school(self):
        self.client.force_authenticate(self.student)
        resp = self.client.post("/api/schools/", {"name": "Test High"}, format="json")
        self.assertEqual(resp.status_code, 403)

    def test_school_year_label_and_uniqueness(self):
        self.client.force_authenticate(self.director)
        school = self.client.post("/api/schools/", {"name": "Test High"}, format="json").data
        resp = self.client.post(
            "/api/school-years/",
            {"school": school["id"], "start_year": 2026, "is_current": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["label"], "2026-27")
        dup = self.client.post(
            "/api/school-years/",
            {"school": school["id"], "start_year": 2026},
            format="json",
        )
        self.assertEqual(dup.status_code, 400)


class SeedDemoTests(TestCase):
    """seed_demo must be idempotent and repair stale demo passwords (D30).

    Runs against the test DB via Django's transactional rollback; each test
    is independent of execution order.
    """

    def run_seed(self):
        call_command("seed_demo", stdout=io.StringIO())

    def test_seed_demo_resets_existing_demo_password(self):
        stale = User.objects.create_user(
            username="director",
            email="director@demo.caesura-core",
            password="old-wrong-password",
            first_name="Stale",
            last_name="Director",
            role=User.Role.DIRECTOR,
        )
        self.run_seed()
        stale.refresh_from_db()
        self.assertTrue(stale.check_password(DEMO_PASSWORD))
        self.assertFalse(stale.check_password("old-wrong-password"))

    def test_seed_demo_idempotent_and_creates_all_demo_users(self):
        self.run_seed()
        self.run_seed()
        demo_users = User.objects.filter(email__endswith=DEMO_EMAIL_DOMAIN)
        self.assertEqual(demo_users.count(), 4)
        for user in demo_users:
            self.assertTrue(user.check_password(DEMO_PASSWORD), user.email)

    def test_seed_demo_does_not_duplicate_students(self):
        self.run_seed()
        after_first = Student.objects.filter(school__short_name="RIVERBEND").count()
        self.run_seed()
        after_second = Student.objects.filter(school__short_name="RIVERBEND").count()
        self.assertEqual(after_first, len(DEMO_STUDENTS))
        self.assertEqual(after_second, after_first)
