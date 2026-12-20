from rest_framework import serializers
from django.db import transaction
from .models import Ingredient, Recipe, RecipeIngredient, RecipeStep, Status
from .validation import (
    validate_kcal_consistency,
    validate_status_change,
    validate_steps_sequence,
    validate_unique_in_list,
    validate_unit_matches_ingredient)


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "ingredient_name", "unit", "kcal_per_100g", "kcal_source"]

    def validate(self, attrs):
        ##podane kcal bez źródła = wpisane ręcznie
        if attrs.get("kcal_per_100g") is not None and "kcal_source" not in attrs and not self.instance:
            attrs["kcal_source"] = Ingredient.KcalSource.MANUAL
        validate_kcal_consistency(attrs, self.instance)
        return attrs


class RecipeStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecipeStep
        fields = ["step_number", "description"]


class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(source="ingredient.ingredient_name", read_only=True)

    class Meta:
        model = RecipeIngredient
        fields = ["ingredient", "ingredient_name", "quantity", "unit"]

    def validate(self, attrs):
        validate_unit_matches_ingredient(attrs, self.instance)
        return attrs


class RecipeSerializer(serializers.ModelSerializer):
    owner = serializers.CharField(source="owner.display_name", read_only=True)
    ##status opcjonalny, domyślnie draft
    status = serializers.SlugRelatedField(
        slug_field="status_name", queryset=Status.objects.all(), required=False)
    ##w API nazywa się ingredients, w modelu recipe_ingredients (tabela pośrednia)
    ingredients = RecipeIngredientSerializer(many=True, source="recipe_ingredients", allow_empty=False)
    steps = RecipeStepSerializer(many=True, allow_empty=False)

    class Meta:
        model = Recipe
        fields = ["id", "owner", "status", "name", "description", "preparation_time",
                  "servings_number", "meal_types", "tags", "ingredients", "steps"]

    def validate(self, attrs):
        user = self.context["request"].user
        if "status" in attrs:
            validate_status_change(user, attrs["status"].status_name)
        ##kroki i składniki zagnieżdżone: UniqueConstraint z bazy ich nie sprawdzi
        if "steps" in attrs:
            validate_unique_in_list(attrs["steps"], "step_number", "steps")
            validate_steps_sequence(attrs["steps"])
        if "recipe_ingredients" in attrs:
            validate_unique_in_list(attrs["recipe_ingredients"], "ingredient", "ingredients")
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        steps = validated_data.pop("steps")
        ingredients = validated_data.pop("recipe_ingredients")
        meal_types = validated_data.pop("meal_types", [])
        tags = validated_data.pop("tags", [])
        status = validated_data.pop("status", None) or Status.objects.get(status_name="draft")
        recipe = Recipe.objects.create(
            owner=self.context["request"].user, status=status, **validated_data)
        recipe.meal_types.set(meal_types)
        recipe.tags.set(tags)
        RecipeStep.objects.bulk_create([RecipeStep(recipe=recipe, **s) for s in steps])
        RecipeIngredient.objects.bulk_create([RecipeIngredient(recipe=recipe, **i) for i in ingredients])
        return recipe

    ##update (PUT/PATCH) z zagnieżdżonymi listami do dopisania w kolejnym kroku


class RatingInputSerializer(serializers.Serializer):
    ##body z PDF: {"rating": int}, przepis i użytkownik z adresu i tokenu
    rating = serializers.IntegerField(min_value=1, max_value=5)