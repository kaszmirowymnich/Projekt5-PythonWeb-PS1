from rest_framework.test import APITestCase

from users.models import User


class RecipeEndpointTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser(
            email="owner@example.com", password="LongPass123!", display_name="owner"
        )
        self.other_user = User.objects.create_user(
            email="other@example.com", password="LongPass123!", display_name="other"
        )
        self.client.force_authenticate(self.owner)
        self.recipe_payload = {
            "name": "Zupa pomidorowa",
            "description": "Prosty przepis",
            "ingredients": {"pomidor": {"quantity": 3, "unit": "szt"}},
            "instructions": ["Pokrój pomidory", "Gotuj"],
            "category": "obiad",
            "is_published": True,
        }

    def test_create_and_retrieve_recipe(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["category"], "obiad")
        self.assertEqual(created.data["ingredients"]["pomidor"]["unit"], "szt")

        retrieved = self.client.get(f"/api/recipes/{created.data['id']}")
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.data["instructions"], ["Pokrój pomidory", "Gotuj"])

    def test_only_recipe_owner_can_update_or_delete(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_url = f"/api/recipes/{created.data['id']}"
        self.client.force_authenticate(self.other_user)

        self.assertEqual(
            self.client.put(recipe_url, self.recipe_payload, format="json").status_code,
            403,
        )
        self.assertEqual(self.client.delete(recipe_url).status_code, 403)

    def test_rating_favorites_and_top_recipe(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_id = created.data["id"]

        rating_response = self.client.put(
            f"/api/recipes/{recipe_id}/rating", {"rating": 5}, format="json"
        )
        self.assertEqual(rating_response.status_code, 204)
        self.assertEqual(
            self.client.get(f"/api/recipes/{recipe_id}/rating").data,
            {"average": 5.0, "count": 1},
        )
        self.assertEqual(
            self.client.get(f"/api/recipes/{recipe_id}/user_rating").data,
            {"rating": 5},
        )

        self.assertEqual(
            self.client.post(f"/api/recipes/{recipe_id}/favorite").status_code, 204
        )
        favorites = self.client.get("/api/users/me/favorites")
        self.assertEqual(favorites.status_code, 200)
        self.assertEqual([recipe["id"] for recipe in favorites.data], [recipe_id])
        self.assertEqual(
            self.client.get("/api/recipes/top?by=rating").data[0]["id"], recipe_id
        )
        self.assertEqual(
            self.client.delete(f"/api/recipes/{recipe_id}/favorite").status_code, 204
        )

    def test_publish_requires_recipe_owner(self):
        self.recipe_payload["is_published"] = False
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_id = created.data["id"]

        self.client.force_authenticate(self.other_user)
        denied = self.client.patch(
            f"/api/recipes/{recipe_id}/publish", {"is_published": True}, format="json"
        )
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.owner)
        published = self.client.patch(
            f"/api/recipes/{recipe_id}/publish", {"is_published": True}, format="json"
        )
        self.assertEqual(published.status_code, 200)
        self.assertTrue(published.data["is_published"])
