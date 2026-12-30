import io

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.schools.models import School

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


class CreateSchoolCommandTests(TestCase):
    """createschool bootstraps a school + its first director (D32)."""

    def run_command(self, **overrides):
        options = {
            "name": "Lincoln High School",
            "username": "director1",
            "email": "director1@school.edu",
            "password": "bootstrap-pw1",
            "first_name": "Dana",
            "last_name": "Director",
        }
        options.update(overrides)
        out = io.StringIO()
        call_command("createschool", stdout=out, **options)
        return out.getvalue()

    def test_creates_school_and_director(self):
        self.run_command()
        school = School.objects.get(name="Lincoln High School")
        user = User.objects.get(username="director1")
        self.assertEqual(user.role, User.Role.DIRECTOR)
        self.assertEqual(user.school_id, school.pk)
        self.assertEqual(user.email, "director1@school.edu")
        self.assertTrue(user.check_password("bootstrap-pw1"))

    def test_idempotent_does_not_duplicate_and_keeps_password(self):
        self.run_command()
        out = self.run_command(password="a-different-password")
        self.assertEqual(School.objects.filter(name="Lincoln High School").count(), 1)
        self.assertEqual(User.objects.filter(username="director1").count(), 1)
        user = User.objects.get(username="director1")
        # Existing password must NOT be overwritten (unlike seed_demo/D30).
        self.assertTrue(user.check_password("bootstrap-pw1"))
        self.assertFalse(user.check_password("a-different-password"))
        self.assertIn("already exists", out)

    def test_repairs_existing_user_role_and_school(self):
        school = School.objects.create(name="Lincoln High School")
        User.objects.create_user(
            username="director1",
            email="old@test.local",
            password="pw12345678",
            first_name="Old",
            last_name="User",
            role=User.Role.STUDENT,
        )
        self.run_command()
        user = User.objects.get(username="director1")
        self.assertEqual(user.role, User.Role.DIRECTOR)
        self.assertEqual(user.school_id, school.pk)

    def test_requires_password(self):
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("createschool", name="X High", username="u", email="u@x.edu")
