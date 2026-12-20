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
            "preparation_time": 25,
            "servings_number": 2,
            "ingredients": {"pomidor": {"quantity": 3, "unit": "szt"}},
            "instructions": ["Pokrój pomidory", "Gotuj"],
            "category": "obiad",
            "is_published": True,
        }

    def test_create_and_retrieve_recipe(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["category"], "obiad")
        self.assertEqual(created.data["preparation_time"], 25)
        self.assertEqual(created.data["servings_number"], 2)
        self.assertEqual(created.data["ingredients"]["pomidor"]["unit"], "szt")

        retrieved = self.client.get(f"/api/recipes/{created.data['id']}")
        self.assertEqual(retrieved.status_code, 200)
        self.assertEqual(retrieved.data["instructions"], ["Pokrój pomidory", "Gotuj"])

    def test_patch_updates_only_sent_fields(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_url = f"/api/recipes/{created.data['id']}"

        updated = self.client.patch(
            recipe_url, {"description": "Zmieniony opis"}, format="json"
        )

        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["description"], "Zmieniony opis")
        self.assertEqual(
            updated.data["ingredients"], self.recipe_payload["ingredients"]
        )
        self.assertEqual(
            updated.data["instructions"], self.recipe_payload["instructions"]
        )
        self.assertEqual(updated.data["category"], "obiad")
        self.assertEqual(updated.data["preparation_time"], 25)
        self.assertEqual(updated.data["servings_number"], 2)

    def test_only_recipe_owner_can_update_or_delete(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_url = f"/api/recipes/{created.data['id']}"
        self.client.force_authenticate(self.other_user)

        self.assertEqual(
            self.client.put(recipe_url, self.recipe_payload, format="json").status_code,
            403,
        )
        self.assertEqual(self.client.delete(recipe_url).status_code, 403)

    def test_admin_can_retrieve_update_and_delete_another_users_draft(self):
        self.client.force_authenticate(self.other_user)
        draft_payload = {**self.recipe_payload, "is_published": False}
        created = self.client.post("/api/recipes", draft_payload, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        recipe_url = f"/api/recipes/{created.data['id']}"

        self.client.force_authenticate(self.owner)
        retrieved = self.client.get(recipe_url)
        self.assertEqual(retrieved.status_code, 200)
        self.assertFalse(retrieved.data["is_published"])

        updated = self.client.patch(
            recipe_url, {"description": "Zmienione przez administratora"}, format="json"
        )
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertEqual(updated.data["description"], "Zmienione przez administratora")

        deleted = self.client.delete(recipe_url)
        self.assertEqual(deleted.status_code, 204)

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

    def test_rating_summary_is_public_but_rating_write_requires_auth(self):
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_id = created.data["id"]
        self.client.force_authenticate(user=None)

        summary = self.client.get(f"/api/recipes/{recipe_id}/rating")
        write = self.client.put(
            f"/api/recipes/{recipe_id}/rating", {"rating": 4}, format="json"
        )

        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.data, {"average": 0, "count": 0})
        self.assertEqual(write.status_code, 401)

    def test_regular_author_can_create_published_recipe(self):
        self.client.force_authenticate(self.other_user)

        created = self.client.post("/api/recipes", self.recipe_payload, format="json")

        self.assertEqual(created.status_code, 201, created.data)
        self.assertTrue(created.data["is_published"])

    def test_regular_author_can_publish_own_recipe_but_not_anothers(self):
        outsider = User.objects.create_user(
            email="outsider@example.com",
            password="LongPass123!",
            display_name="outsider",
        )
        self.recipe_payload["is_published"] = False
        self.client.force_authenticate(self.other_user)
        created = self.client.post("/api/recipes", self.recipe_payload, format="json")
        recipe_id = created.data["id"]

        self.client.force_authenticate(outsider)
        outsider_denied = self.client.patch(
            f"/api/recipes/{recipe_id}/publish",
            {"is_published": True},
            format="json",
        )
        self.assertEqual(outsider_denied.status_code, 403)

        self.client.force_authenticate(self.other_user)
        denied = self.client.patch(
            f"/api/recipes/{recipe_id}/publish", {"is_published": True}, format="json"
        )
        self.assertEqual(denied.status_code, 200, denied.data)
        self.assertTrue(denied.data["is_published"])

    def test_admin_can_publish_another_users_recipe(self):
        self.client.force_authenticate(self.other_user)
        payload = {**self.recipe_payload, "is_published": False}
        created = self.client.post("/api/recipes", payload, format="json")
        recipe_id = created.data["id"]

        self.client.force_authenticate(self.owner)
        published = self.client.patch(
            f"/api/recipes/{recipe_id}/publish", {"is_published": True}, format="json"
        )

        self.assertEqual(published.status_code, 200, published.data)
        self.assertTrue(published.data["is_published"])
