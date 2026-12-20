from rest_framework import serializers
from recipes.validation import validate_owns_daily_plan, validate_unit_matches_ingredient
from .models import DailyPlan, MealPlanner, Pantry, ShoppingList


class PantrySerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    ingredient_name = serializers.CharField(source="ingredient.ingredient_name", read_only=True)

    class Meta:
        model = Pantry
        fields = ["user", "ingredient", "ingredient_name", "quantity", "unit"]

    def get_unique_together_validators(self):
        ##PUT /api/pantry/ nadpisuje istniejące pozycje (update_or_create w widoku),
        ##więc automatyczny walidator pary user+ingredient by to blokował
        return []

    def validate(self, attrs):
        validate_unit_matches_ingredient(attrs, self.instance)
        return attrs


class DailyPlanSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    ##UNIQUE user+date sprawdza DRF sam (400 zamiast 500)
    class Meta:
        model = DailyPlan
        fields = ["id", "user", "date", "daily_kcal_limit"]


class MealPlannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = MealPlanner
        fields = ["id", "daily_plan", "recipe", "meal_type", "servings"]

    def validate(self, attrs):
        user = self.context["request"].user
        daily_plan = attrs.get("daily_plan", getattr(self.instance, "daily_plan", None))
        recipe = attrs.get("recipe", getattr(self.instance, "recipe", None))
        validate_owns_daily_plan(user, daily_plan)
        ##planować można opublikowane przepisy i własne
        if recipe.status.status_name != "published" and recipe.owner_id != user.id:
            raise serializers.ValidationError({"recipe": "Można planować tylko opublikowane lub własne przepisy."})
        return attrs


class ShoppingListSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())
    ingredient_name = serializers.CharField(source="ingredient.ingredient_name", read_only=True)

    class Meta:
        model = ShoppingList
        fields = ["id", "user", "ingredient", "ingredient_name", "quantity", "unit", "is_purchased"]

    def validate(self, attrs):
        validate_unit_matches_ingredient(attrs, self.instance)
        return attrs
