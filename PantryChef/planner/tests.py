from decimal import Decimal

from rest_framework.test import APITestCase

from recipes.models import MealType
from users.models import User


class PantryAndMealPlanEndpointTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_superuser(
            email="planner@example.com", password="LongPass123!", display_name="planner"
        )
        self.client.force_authenticate(self.user)
        response = self.client.post(
            "/api/recipes",
            {
                "name": "Pomidorowa",
                "description": "Zupa",
                "preparation_time": 30,
                "servings_number": 2,
                "ingredients": {"pomidor": {"quantity": 3, "unit": "szt"}},
                "instructions": ["Gotuj"],
                "category": "obiad",
                "is_published": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.recipe_id = response.data["id"]

    def test_pantry_week_plan_and_shopping_list(self):
        pantry_response = self.client.put(
            "/api/pantry",
            {"ingredients": [{"name": "pomidor", "quantity": 1, "unit": "szt"}]},
            format="json",
        )
        self.assertEqual(pantry_response.status_code, 204)
        self.assertEqual(
            self.client.get("/api/pantry").data["ingredients"][0]["name"], "pomidor"
        )
        invalid_pantry = self.client.put(
            "/api/pantry",
            {"ingredients": [{"name": "pomidor", "quantity": 4, "unit": "kg"}]},
            format="json",
        )
        self.assertEqual(invalid_pantry.status_code, 400)
        self.assertEqual(
            self.client.get("/api/pantry").data["ingredients"][0]["quantity"],
            Decimal("1.00"),
        )

        days = {
            "poniedzialek": {
                "sniadanie": None,
                "obiad": {"recipe_id": self.recipe_id, "servings": 4},
                "kolacja": None,
                "deser": None,
            },
            "wtorek": {
                "sniadanie": None,
                "obiad": None,
                "kolacja": None,
                "deser": None,
            },
            "sroda": {"sniadanie": None, "obiad": None, "kolacja": None, "deser": None},
            "czwartek": {
                "sniadanie": None,
                "obiad": None,
                "kolacja": None,
                "deser": None,
            },
            "piatek": {
                "sniadanie": None,
                "obiad": None,
                "kolacja": None,
                "deser": None,
            },
            "sobota": {
                "sniadanie": None,
                "obiad": None,
                "kolacja": None,
                "deser": None,
            },
            "niedziela": {
                "sniadanie": None,
                "obiad": None,
                "kolacja": None,
                "deser": None,
            },
        }
        plan_response = self.client.put(
            "/api/meal-planner",
            {"week": "2026-W48", "daily_kcal_limit": 1800, "days": days},
            format="json",
        )
        self.assertEqual(plan_response.status_code, 200, plan_response.data)
        self.assertEqual(
            self.client.get("/api/meal-planner?week=2026-W48").data["days"][
                "poniedzialek"
            ]["obiad"],
            self.recipe_id,
        )
        plan = self.client.get("/api/meal-planner?week=2026-W48").data
        self.assertEqual(plan["servings"]["poniedzialek"]["obiad"], 4)
        activity = self.client.get("/api/dashboard").data["recent_activity"]
        self.assertEqual(activity[0]["recipe_id"], self.recipe_id)

        shopping_list = self.client.get("/api/shopping-list?week=2026-W48")
        self.assertEqual(shopping_list.status_code, 200)
        missing = shopping_list.json()["missing_only"]
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]["name"], "pomidor")
        self.assertEqual(missing[0]["unit"], "szt")
        self.assertEqual(missing[0]["quantity"], 5.0)

    def test_pantry_matching_and_dashboard(self):
        self.client.put(
            "/api/pantry",
            {"ingredients": [{"name": "pomidor", "quantity": 1, "unit": "szt"}]},
            format="json",
        )
        matching = self.client.get("/api/recipes/by-pantry?max_missing=1")
        self.assertEqual(matching.status_code, 200)
        self.assertEqual([recipe["id"] for recipe in matching.data], [self.recipe_id])

        dashboard = self.client.get("/api/dashboard")
        self.assertEqual(dashboard.status_code, 200)
        self.assertEqual(dashboard.data["my_recipes_count"], 1)
        self.assertEqual(dashboard.data["top_recipes"][0]["id"], self.recipe_id)

    def test_ascii_meal_type_reuses_polish_fixture_name(self):
        MealType.objects.get_or_create(meal_type_name="śniadanie")
        days = {
            day: {meal: None for meal in ("sniadanie", "obiad", "kolacja", "deser")}
            for day in (
                "poniedzialek",
                "wtorek",
                "sroda",
                "czwartek",
                "piatek",
                "sobota",
                "niedziela",
            )
        }
        days["poniedzialek"]["sniadanie"] = self.recipe_id

        response = self.client.put(
            "/api/meal-planner",
            {"week": "2026-W48", "days": days},
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(MealType.objects.filter(meal_type_name="śniadanie").count(), 1)
        self.assertEqual(MealType.objects.filter(meal_type_name="sniadanie").count(), 0)
