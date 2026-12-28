from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.ensembles.models import Ensemble, Section, StudentEnsemble
from apps.schools.models import School, SchoolYear
from apps.students.models import Student

User = get_user_model()


class EnsembleAPITests(APITestCase):
    def setUp(self):
        self.school = School.objects.create(name="Test High", short_name="TEST")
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
            username="par",
            email="par@test.local",
            password="pw12345678",
            first_name="Pat",
            last_name="Parent",
            role=User.Role.PARENT,
            school=self.school,
        )
        self.year = SchoolYear.objects.create(school=self.school, start_year=2026, is_current=True)
        self.prev_year = SchoolYear.objects.create(school=self.school, start_year=2025)
        self.section = Section.objects.create(school=self.school, name="Woodwinds")
        self.ensemble = Ensemble.objects.create(school=self.school, name="Marching Band")
        self.student = Student.objects.create(
            school=self.school,
            first_name="Sam",
            last_name="Student",
            grade=11,
            instrument="Flute",
            section="Woodwinds",
        )
        self.other = Student.objects.create(
            school=self.school,
            first_name="Grace",
            last_name="Holloway",
            grade=12,
            instrument="Trumpet",
            section="Brass",
        )

    def test_director_creates_section_and_ensemble(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/sections/", {"school": self.school.id, "name": "Brass"}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        resp = self.client.post(
            "/api/ensembles/",
            {"school": self.school.id, "name": "Concert Band", "section": self.section.id},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data["section_name"], "Woodwinds")

    def test_membership_is_per_school_year_and_preserves_history(self):
        self.client.force_authenticate(self.director)
        payload = {
            "student": self.student.id,
            "ensemble": self.ensemble.id,
            "section": self.section.id,
            "role": "member",
        }
        resp = self.client.post(
            "/api/student-ensembles/", {**payload, "school_year": self.prev_year.id}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        # Same student + ensemble in the new year is a distinct row, not an overwrite.
        resp = self.client.post(
            "/api/student-ensembles/", {**payload, "school_year": self.year.id}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(StudentEnsemble.objects.filter(student=self.student).count(), 2)
        # Duplicate for the same year is rejected.
        resp = self.client.post(
            "/api/student-ensembles/", {**payload, "school_year": self.year.id}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get(f"/api/students/?school_year={self.prev_year.id}").data
        self.assertEqual(resp["count"], 1)

    def test_cross_school_membership_rejected(self):
        other_school = School.objects.create(name="Other High", short_name="OTHER")
        outsider = Student.objects.create(
            school=other_school,
            first_name="Out",
            last_name="Sider",
            grade=10,
            instrument="Tuba",
            section="Brass",
        )
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/student-ensembles/",
            {"student": outsider.id, "ensemble": self.ensemble.id, "school_year": self.year.id},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_parent_sees_only_own_child_memberships(self):
        from apps.students.models import StudentGuardian

        StudentGuardian.objects.create(
            student=self.student, user=self.parent, name="Pat Parent", is_primary=True
        )
        StudentEnsemble.objects.create(
            student=self.student, ensemble=self.ensemble, school_year=self.year
        )
        StudentEnsemble.objects.create(
            student=self.other, ensemble=self.ensemble, school_year=self.year
        )
        self.client.force_authenticate(self.parent)
        data = self.client.get("/api/student-ensembles/").data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["student"], self.student.id)

    def test_parent_cannot_write_memberships(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/student-ensembles/",
            {"student": self.student.id, "ensemble": self.ensemble.id, "school_year": self.year.id},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)
