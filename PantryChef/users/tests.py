from rest_framework.test import APITestCase


class AuthenticationEndpointTests(APITestCase):
    def test_registration_login_and_current_user(self):
        registration = self.client.post(
            "/api/users/register",
            {
                "username": "chef-one",
                "email": "chef@example.com",
                "password": "LongPass123!",
            },
            format="json",
        )
        self.assertEqual(registration.status_code, 201)

        token_response = self.client.post(
            "/api/token",
            {"email": "chef@example.com", "password": "LongPass123!"},
            format="json",
        )
        self.assertEqual(token_response.status_code, 200)
        self.assertIn("access", token_response.data)
        self.assertIn("refresh", token_response.data)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {token_response.data['access']}"
        )
        profile = self.client.get("/api/users/me")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(
            profile.data, {"username": "chef-one", "email": "chef@example.com"}
        )
