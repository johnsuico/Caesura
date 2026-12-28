from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class AuthAPITests(APITestCase):
    def test_register_creates_user(self):
        resp = self.client.post(
            "/api/auth/register/",
            {
                "username": "newdir",
                "email": "newdir@test.local",
                "password": "password123",
                "first_name": "New",
                "last_name": "Director",
                "role": "director",
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(User.objects.filter(username="newdir").exists())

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
