from django.db import transaction
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import Ingredient, MealType, Recipe, RecipeIngredient, RecipeStep, Status
from .validation import (
    validate_kcal_consistency,
    validate_status_change,
    validate_steps_sequence,
    validate_unique_in_list,
    validate_unit_matches_ingredient,
)
from .normalization import api_meal_type_name, canonical_meal_type


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ["id", "ingredient_name", "unit", "kcal_per_100g", "kcal_source"]

    def validate(self, attrs):
        if (
            attrs.get("kcal_per_100g") is not None
            and "kcal_source" not in attrs
            and not self.instance
        ):
            attrs["kcal_source"] = Ingredient.KcalSource.MANUAL
        validate_kcal_consistency(attrs, self.instance)
        return attrs


class RecipeStepSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecipeStep
        fields = ["step_number", "description"]


class RecipeIngredientSerializer(serializers.ModelSerializer):
    ingredient_name = serializers.CharField(
        source="ingredient.ingredient_name", read_only=True
    )

    class Meta:
        model = RecipeIngredient
        fields = ["ingredient", "ingredient_name", "quantity", "unit"]

    def validate(self, attrs):
        validate_unit_matches_ingredient(attrs, self.instance)
        return attrs


class RatingInputSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)


class RecipeSerializer(serializers.ModelSerializer):
    category = serializers.CharField(write_only=True, required=True)
    ingredients = serializers.JSONField(write_only=True)
    instructions = serializers.ListField(
        child=serializers.CharField(allow_blank=False), write_only=True
    )
    preparation_time = serializers.IntegerField(min_value=1)
    servings_number = serializers.IntegerField(min_value=1)
    is_published = serializers.BooleanField(required=False, default=False)
    ingredients_data = serializers.SerializerMethodField()
    instructions_data = serializers.SerializerMethodField()
    category_data = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = [
            "id",
            "name",
            "description",
            "preparation_time",
            "servings_number",
            "ingredients",
            "ingredients_data",
            "instructions",
            "instructions_data",
            "category",
            "category_data",
            "is_published",
        ]
        read_only_fields = [
            "id",
            "ingredients_data",
            "instructions_data",
            "category_data",
        ]

    def validate_category(self, value):
        normalized = canonical_meal_type(value)
        if normalized not in {"śniadanie", "obiad", "deser", "kolacja"}:
            raise serializers.ValidationError("Nieprawidłowa kategoria przepisu.")
        return normalized

    def validate_ingredients(self, value):
        if not isinstance(value, dict) or not value:
            raise serializers.ValidationError(
                "Podaj składniki jako niepusty obiekt JSON."
            )
        names = [name.strip() for name in value if isinstance(name, str)]
        validate_unique_in_list(
            [{"name": name} for name in names], "name", "ingredients"
        )
        for name, details in value.items():
            if not isinstance(name, str) or not name.strip():
                raise serializers.ValidationError("Nazwa składnika nie może być pusta.")
            if not isinstance(details, dict) or "quantity" not in details:
                raise serializers.ValidationError(
                    "Każdy składnik musi zawierać quantity oraz opcjonalnie unit."
                )
            try:
                quantity = float(details["quantity"])
            except (TypeError, ValueError):
                raise serializers.ValidationError(
                    f"Nieprawidłowa ilość składnika: {name}."
                )
            if quantity <= 0:
                raise serializers.ValidationError(
                    f"Ilość składnika {name} musi być dodatnia."
                )
            ingredient = Ingredient.objects.filter(ingredient_name=name.strip()).first()
            if ingredient:
                validate_unit_matches_ingredient(
                    {
                        "ingredient": ingredient,
                        "unit": details.get("unit", ingredient.unit),
                    }
                )
        return value

    def validate(self, attrs):
        instructions = attrs.get("instructions")
        if instructions is not None:
            steps = [
                {"step_number": index, "description": text}
                for index, text in enumerate(instructions, start=1)
            ]
            validate_unique_in_list(steps, "step_number", "instructions")
            validate_steps_sequence(steps)
        if attrs.get("is_published"):
            request_user = self.context["request"].user
            owner_id = self.instance.owner_id if self.instance else request_user.id
            validate_status_change(request_user, "published", owner_id)
        return attrs

    @extend_schema_field(serializers.DictField(child=serializers.JSONField()))
    def get_ingredients_data(self, obj):
        return {
            item.ingredient.ingredient_name: {
                "quantity": item.quantity,
                "unit": item.unit,
            }
            for item in obj.recipe_ingredients.select_related("ingredient")
        }

    @extend_schema_field(serializers.ListField(child=serializers.CharField()))
    def get_instructions_data(self, obj):
        return list(obj.steps.values_list("description", flat=True))

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_category_data(self, obj):
        category = obj.meal_types.first()
        return api_meal_type_name(category.meal_type_name) if category else None

    def to_representation(self, instance):
        result = super().to_representation(instance)
        result["ingredients"] = result.pop("ingredients_data")
        result["instructions"] = result.pop("instructions_data")
        result["category"] = result.pop("category_data")
        result["is_published"] = instance.status.status_name == "published"
        return result

    @transaction.atomic
    def create(self, validated_data):
        ingredients = validated_data.pop("ingredients")
        instructions = validated_data.pop("instructions")
        category = validated_data.pop("category")
        is_published = validated_data.pop("is_published", False)
        recipe = Recipe.objects.create(
            owner=self.context["request"].user,
            status=Status.objects.get_or_create(
                status_name="published" if is_published else "draft"
            )[0],
            **validated_data,
        )
        self._set_relations(recipe, ingredients, instructions, category)
        return recipe

    @transaction.atomic
    def update(self, instance, validated_data):
        ingredients = validated_data.pop("ingredients", None)
        instructions = validated_data.pop("instructions", None)
        category = validated_data.pop("category", None)
        is_published = validated_data.pop("is_published", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if is_published is not None:
            instance.status, _ = Status.objects.get_or_create(
                status_name="published" if is_published else "draft"
            )
        instance.save()
        self._set_relations(
            instance,
            ingredients=ingredients,
            instructions=instructions,
            category=category,
        )
        return instance

    @staticmethod
    def _set_relations(recipe, ingredients=None, instructions=None, category=None):
        if ingredients is not None:
            recipe.recipe_ingredients.all().delete()
            for name, details in ingredients.items():
                ingredient, _ = Ingredient.objects.get_or_create(
                    ingredient_name=name.strip(),
                    defaults={"unit": details.get("unit", "szt")},
                )
                unit = details.get("unit", ingredient.unit)
                RecipeIngredient.objects.create(
                    recipe=recipe,
                    ingredient=ingredient,
                    quantity=details["quantity"],
                    unit=unit,
                )
        if instructions is not None:
            recipe.steps.all().delete()
            RecipeStep.objects.bulk_create(
                [
                    RecipeStep(
                        recipe=recipe, step_number=index, description=instruction
                    )
                    for index, instruction in enumerate(instructions, start=1)
                ]
            )
        if category is not None:
            recipe.meal_types.set(
                [MealType.objects.get_or_create(meal_type_name=category)[0]]
            )
