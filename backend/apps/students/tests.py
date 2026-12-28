from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class StudentAPITests(APITestCase):
    def setUp(self):
        from apps.schools.models import School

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
        self.student_user = User.objects.create_user(
            username="sam",
            email="sam@test.local",
            password="pw12345678",
            first_name="Sam",
            last_name="Student",
            role=User.Role.STUDENT,
            school=self.school,
        )
        self.student = self._create_student(
            "Sam", "Student", 11, "Flute", "Woodwinds", user=self.student_user
        )
        self._create_student("Grace", "Holloway", 12, "Trumpet", "Brass")

    def _create_student(self, first, last, grade, instrument, section, user=None):
        from apps.students.models import Student

        return Student.objects.create(
            user=user,
            school=self.school,
            first_name=first,
            last_name=last,
            grade=grade,
            instrument=instrument,
            section=section,
        )

    def test_director_can_create_student(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/students/",
            {
                "school": self.school.id,
                "first_name": "New",
                "last_name": "Kid",
                "grade": 9,
                "instrument": "Tuba",
                "section": "Brass",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)

    def test_invalid_grade_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/students/",
            {
                "school": self.school.id,
                "first_name": "New",
                "last_name": "Kid",
                "grade": 8,
                "instrument": "Tuba",
                "section": "Brass",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_student_sees_only_self(self):
        self.client.force_authenticate(self.student_user)
        resp = self.client.get("/api/students/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["id"], self.student.id)

    def test_filter_by_instrument(self):
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/students/?instrument=Trumpet")
        self.assertEqual(resp.data["count"], 1)
        self.assertEqual(resp.data["results"][0]["last_name"], "Holloway")


class GuardianAPITests(APITestCase):
    def setUp(self):
        from apps.schools.models import School

        self.school = School.objects.create(name="Test High", short_name="TEST")
        self.director = User.objects.create_user(
            username="dir", email="dir@test.local", password="pw12345678",
            first_name="Di", last_name="Rektor", role=User.Role.DIRECTOR, school=self.school,
        )
        self.parent = User.objects.create_user(
            username="par", email="par@test.local", password="pw12345678",
            first_name="Pat", last_name="Parent", role=User.Role.PARENT, school=self.school,
        )
        self.student = self._student("Sam", "Student", 11, "Flute", "Woodwinds")
        self.other = self._student("Grace", "Holloway", 12, "Trumpet", "Brass")

    def _student(self, first, last, grade, instrument, section):
        from apps.students.models import Student

        return Student.objects.create(
            school=self.school, first_name=first, last_name=last,
            grade=grade, instrument=instrument, section=section,
        )

    def test_director_creates_guardian_link_and_parent_sees_only_child(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/guardian-contacts/",
            {"student": self.student.id, "user": self.parent.id, "name": "Pat Parent",
             "relationship": "guardian", "email": "par@test.local", "is_primary": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.data)
        self.client.force_authenticate(self.parent)
        data = self.client.get("/api/students/").data
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["id"], self.student.id)
        self.assertEqual(data["results"][0]["guardian_contacts"][0]["name"], "Pat Parent")
        self.assertEqual(self.client.get("/api/guardian-contacts/").data["count"], 1)

    def test_parent_without_link_sees_no_students(self):
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/students/").data["count"], 0)
        self.assertEqual(self.client.get("/api/guardian-contacts/").data["count"], 0)

    def test_linking_non_parent_user_rejected(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/guardian-contacts/",
            {"student": self.student.id, "user": self.director.id, "name": "Di"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_second_primary_guardian_rejected(self):
        from apps.students.models import StudentGuardian

        StudentGuardian.objects.create(
            student=self.student, name="First", is_primary=True
        )
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/guardian-contacts/",
            {"student": self.student.id, "name": "Second", "is_primary": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_parent_cannot_write_guardians(self):
        self.client.force_authenticate(self.parent)
        resp = self.client.post(
            "/api/guardian-contacts/",
            {"student": self.student.id, "name": "Self"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)
