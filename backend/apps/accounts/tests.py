from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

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
