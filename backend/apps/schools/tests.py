from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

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
