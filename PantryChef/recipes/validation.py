from rest_framework import serializers


def validate_unit_matches_ingredient(attrs, instance=None):
    """RecipeIngredient, Pantry, ShoppingList: unit == Ingredient.unit."""
    ingredient = attrs.get("ingredient", getattr(instance, "ingredient", None))
    unit = attrs.get("unit", getattr(instance, "unit", None))
    if ingredient is not None and unit is not None and unit != ingredient.unit:
        raise serializers.ValidationError(
            {"unit": f"Jednostka musi być taka jak składnika: {ingredient.unit}."}
        )


def validate_kcal_consistency(attrs, instance=None):
    """Ingredient: kcal_per_100g = NULL <=> kcal_source = 'none'."""
    kcal = attrs.get("kcal_per_100g", getattr(instance, "kcal_per_100g", None))
    source = attrs.get("kcal_source", getattr(instance, "kcal_source", "none"))
    if kcal is None and source != "none":
        raise serializers.ValidationError(
            {"kcal_source": "Bez wartości kcal źródło musi mieć wartość 'none'."}
        )
    if kcal is not None and source == "none":
        raise serializers.ValidationError(
            {
                "kcal_source": "Przy podanych kcal wskaż źródło: manual, api lub ai_estimate."
            }
        )


def validate_unique_in_list(items, key, field_name):
    """Zagnieżdżone listy przy tworzeniu przepisu (kroki, składniki):
    UniqueTogetherValidator ich nie sprawdza, bo przepis jeszcze nie istnieje."""
    values = [item[key] for item in items]
    if len(values) != len(set(values)):
        raise serializers.ValidationError(
            {field_name: f"Powtórzone wartości pola '{key}'."}
        )


def validate_steps_sequence(steps):
    """Kroki mają mieć numery 1..N bez dziur (reguła aplikacji, opcjonalna)."""
    numbers = sorted(s["step_number"] for s in steps)
    if numbers != list(range(1, len(numbers) + 1)):
        raise serializers.ValidationError({"steps": "Numery kroków muszą być kolejno"})


def validate_status_change(user, new_status_name, recipe_owner_id=None):
    """Owners may publish their own recipes; only admins may reject or publish others."""
    is_admin = user.role.role_name == "admin"
    is_owner = recipe_owner_id is not None and recipe_owner_id == user.id
    if new_status_name == "published" and not (is_admin or is_owner):
        raise serializers.ValidationError(
            {"status": "Tylko autor lub administrator może opublikować przepis."}
        )
    if new_status_name == "rejected" and not is_admin:
        raise serializers.ValidationError(
            {"status": "Tylko administrator może odrzucić przepis."}
        )


def validate_owns_daily_plan(user, daily_plan):
    """MealPlanner: pozycja musi trafić do dnia tego samego użytkownika."""
    if daily_plan.user_id != user.id:
        raise serializers.ValidationError({"daily_plan": "To nie jest Twój plan dnia."})
