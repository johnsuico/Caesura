from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from apps.schools.models import School

User = get_user_model()


class AuthAPITests(APITestCase):
    def test_register_creates_user(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "newpar",
                "email": "newpar@test.local",
                "password": "password123",
                "first_name": "New",
                "last_name": "Parent",
                "role": "parent",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username="newpar")
        self.assertEqual(user.role, User.Role.PARENT)

    def test_register_rejects_director_role(self):
        # D31: director is not a publicly registrable role.
        before = User.objects.count()
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "evil",
                "email": "evil@test.local",
                "password": "password123",
                "first_name": "Evil",
                "last_name": "Director",
                "role": "director",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username="evil").exists())
        self.assertEqual(User.objects.count(), before)

    def test_register_allows_assistant_parent_student(self):
        # D31: every non-director role remains publicly registrable.
        for role in ("assistant", "parent", "student"):
            with self.subTest(role=role):
                resp = self.client.post(
                    "/api/auth/register/",
                    {
                        "username": f"ok-{role}",
                        "email": f"ok-{role}@test.local",
                        "password": "password123",
                        "first_name": "Ok",
                        "last_name": role.title(),
                        "role": role,
                    },
                    format="json",
                )
                self.assertEqual(resp.status_code, 201)

    def test_register_rejects_unknown_role(self):
        # ChoiceField guard: roles outside User.Role.values are rejected.
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "super",
                "email": "super@test.local",
                "password": "password123",
                "first_name": "Su",
                "last_name": "Per",
                "role": "superuser",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username="super").exists())

    def test_register_rejects_short_password(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "x",
                "email": "x@test.local",
                "password": "short",
                "first_name": "X",
                "last_name": "Y",
                "role": "student",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_token_includes_role_claims(self):
        User.objects.create_user(
            username="dir",
            email="dir@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.DIRECTOR,
        )
        resp = self.client.post(
            "/api/auth/token/", {"username": "dir", "password": "pw12345678"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("access", resp.data)
        from rest_framework_simplejwt.tokens import AccessToken

        claims = AccessToken(resp.data["access"])
        self.assertEqual(claims["role"], "director")
        self.assertEqual(claims["full_name"], "Di Rektor")

    def test_token_response_echoes_identity_fields(self):
        # The SPA reads role/school_id/full_name from the response body
        # (frontend TokenResponse) instead of decoding the JWT.
        User.objects.create_user(
            username="dir2",
            email="dir2@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.ASSISTANT,
        )
        resp = self.client.post(
            "/api/auth/token/", {"username": "dir2", "password": "pw12345678"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("refresh", resp.data)
        self.assertIn("access", resp.data)
        self.assertEqual(resp.data["role"], "assistant")
        self.assertEqual(resp.data["full_name"], "Di Rektor")
        self.assertIsNone(resp.data["school_id"])

    def test_me_requires_auth(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)

    def test_me_returns_profile(self):
        user = User.objects.create_user(
            username="dir",
            email="dir@test.local",
            password="pw12345678",
            first_name="Di",
            last_name="Rektor",
            role=User.Role.DIRECTOR,
        )
        self.client.force_authenticate(user)
        resp = self.client.get("/api/auth/me/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["email"], "dir@test.local")
        self.assertEqual(resp.data["role"], "Director")


class AdminUsersAPITests(APITestCase):
    """Director-only staff creation/listing at /api/auth/users/ (D32)."""

    def make_user(self, username, role, school=None, email=None):
        return User.objects.create_user(
            username=username,
            email=email or f"{username}@test.local",
            password="pw12345678",
            first_name=username.title(),
            last_name="User",
            role=role,
            school=school,
        )

    def setUp(self):
        self.school = School.objects.create(name="Test High")
        self.other_school = School.objects.create(name="Other High")
        self.director = self.make_user("dir", User.Role.DIRECTOR, school=self.school)
        self.assistant = self.make_user("asst", User.Role.ASSISTANT, school=self.school)
        self.student = self.make_user("stu", User.Role.STUDENT, school=self.school)
        self.parent = self.make_user("par", User.Role.PARENT, school=self.school)
        self.schoolless_director = self.make_user("dir-noschool", User.Role.DIRECTOR)

    def create_payload(self, **overrides):
        payload = {
            "username": "newstaff",
            "email": "newstaff@test.local",
            "first_name": "New",
            "last_name": "Staff",
            "phone": "",
            "password": "password123",
            "role": User.Role.ASSISTANT,
        }
        payload.update(overrides)
        return payload

    def test_unauthenticated_post_is_401(self):
        resp = self.client.post("/api/auth/users/", self.create_payload(), format="json")
        self.assertEqual(resp.status_code, 401)

    def test_unauthenticated_get_is_401(self):
        resp = self.client.get("/api/auth/users/")
        self.assertEqual(resp.status_code, 401)

    def test_non_director_roles_get_403(self):
        for user in (self.assistant, self.student, self.parent):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user)
                resp = self.client.post("/api/auth/users/", self.create_payload(), format="json")
                self.assertEqual(resp.status_code, 403)
                resp = self.client.get("/api/auth/users/")
                self.assertEqual(resp.status_code, 403)

    def test_director_can_create_director(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/", self.create_payload(username="dir2", role="director"),
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username="dir2")
        self.assertEqual(user.role, User.Role.DIRECTOR)
        self.assertEqual(user.school_id, self.school.pk)
        self.assertTrue(user.check_password("password123"))
        # Password is usable: it can obtain a JWT.
        token = self.client.post(
            "/api/auth/token/",
            {"username": "dir2", "password": "password123"},
            format="json",
        )
        self.assertEqual(token.status_code, 200)
        self.assertIn("access", token.data)

    def test_body_school_is_ignored_forced_from_caller(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/",
            self.create_payload(username="sneaky", school=self.other_school.pk),
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username="sneaky")
        self.assertEqual(user.school_id, self.school.pk)

    def test_director_can_create_assistant(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post("/api/auth/users/", self.create_payload(), format="json")
        self.assertEqual(resp.status_code, 201)
        user = User.objects.get(username="newstaff")
        self.assertEqual(user.role, User.Role.ASSISTANT)
        self.assertEqual(user.school_id, self.school.pk)

    def test_director_without_school_gets_400(self):
        self.client.force_authenticate(self.schoolless_director)
        before = User.objects.count()
        resp = self.client.post("/api/auth/users/", self.create_payload(), format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username="newstaff").exists())
        self.assertEqual(User.objects.count(), before)

    def test_duplicate_username_is_400(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/", self.create_payload(username="dir"), format="json"
        )
        self.assertEqual(resp.status_code, 400)

    def test_duplicate_email_is_400(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/",
            self.create_payload(username="other", email="dir@test.local"),
            format="json",
        )
        self.assertEqual(resp.status_code, 400)

    def test_short_password_is_400(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/", self.create_payload(password="short"), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username="newstaff").exists())

    def test_unknown_role_is_400(self):
        self.client.force_authenticate(self.director)
        resp = self.client.post(
            "/api/auth/users/", self.create_payload(role="superuser"), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(User.objects.filter(username="newstaff").exists())

    def test_director_get_lists_only_own_school_users(self):
        outside = self.make_user("outsider", User.Role.STUDENT, school=self.other_school)
        self.client.force_authenticate(self.director)
        resp = self.client.get("/api/auth/users/")
        self.assertEqual(resp.status_code, 200)
        usernames = {row["username"] for row in resp.data}
        self.assertIn(self.director.username, usernames)
        self.assertIn(self.assistant.username, usernames)
        self.assertNotIn(outside.username, usernames)
        self.assertEqual(len(resp.data), User.objects.filter(school=self.school).count())

    def test_schoolless_director_get_returns_empty_list(self):
        self.client.force_authenticate(self.schoolless_director)
        resp = self.client.get("/api/auth/users/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data, [])
