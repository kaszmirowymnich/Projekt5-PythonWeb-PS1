from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Avg, Count, Sum
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, extend_schema

from recipes.models import (
    Favourite,
    Ingredient,
    MealType,
    Rating,
    Recipe,
    RecipeIngredient,
)
from recipes.serializers import RecipeSerializer

from .models import DailyPlan, MealPlanner, Pantry

DAYS = ("poniedzialek", "wtorek", "sroda", "czwartek", "piatek", "sobota", "niedziela")
MEALS = ("sniadanie", "obiad", "kolacja", "deser")


def week_start(week):
    try:
        year, week_number = map(int, week.split("-W"))
        return date.fromisocalendar(year, week_number, 1)
    except (AttributeError, TypeError, ValueError):
        raise serializers.ValidationError({"week": "Tydzień musi mieć format YYYY-WW."})


def current_week():
    today = date.today()
    iso_year, iso_week, _ = today.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


class PantryIngredientSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    quantity = serializers.DecimalField(max_digits=8, decimal_places=2, min_value=0)
    unit = serializers.CharField(max_length=10)


class PantryInputSerializer(serializers.Serializer):
    ingredients = PantryIngredientSerializer(many=True)


class PantryResponseSerializer(serializers.Serializer):
    ingredients = PantryIngredientSerializer(many=True)


class PantryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=PantryResponseSerializer)
    def get(self, request):
        rows = Pantry.objects.filter(user=request.user).select_related("ingredient")
        return Response(
            {
                "ingredients": [
                    {
                        "name": row.ingredient.ingredient_name,
                        "quantity": row.quantity,
                        "unit": row.unit,
                    }
                    for row in rows
                ]
            }
        )

    @transaction.atomic
    @extend_schema(request=PantryInputSerializer, responses={204: None})
    def put(self, request):
        input_serializer = PantryInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        Pantry.objects.filter(user=request.user).delete()
        for item in input_serializer.validated_data["ingredients"]:
            ingredient, _ = Ingredient.objects.get_or_create(
                ingredient_name=item["name"].strip(),
                defaults={"unit": item["unit"]},
            )
            Pantry.objects.create(
                user=request.user,
                ingredient=ingredient,
                quantity=item["quantity"],
                unit=item["unit"],
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class MealPlanInputSerializer(serializers.Serializer):
    week = serializers.CharField()
    daily_kcal_limit = serializers.IntegerField(
        min_value=1, allow_null=True, required=False
    )
    days = serializers.DictField(child=serializers.DictField())

    def validate_week(self, value):
        week_start(value)
        return value

    def validate_days(self, days):
        for day in DAYS:
            if day not in days or not isinstance(days[day], dict):
                raise serializers.ValidationError(
                    f"Brakuje poprawnego planu dla dnia {day}."
                )
            unknown_meals = set(days[day]) - set(MEALS)
            if unknown_meals:
                raise serializers.ValidationError(
                    f"Nieznany typ posiłku: {sorted(unknown_meals)[0]}."
                )
            for meal, recipe_id in days[day].items():
                if recipe_id is not None and (
                    isinstance(recipe_id, bool) or not isinstance(recipe_id, int)
                ):
                    raise serializers.ValidationError(
                        f"{day}.{meal} musi być identyfikatorem lub null."
                    )
        return days


class MealPlanPatchSerializer(serializers.Serializer):
    recipe_id = serializers.IntegerField(allow_null=True, required=True)


class MealPlanResponseSerializer(serializers.Serializer):
    week = serializers.CharField()
    daily_kcal_limit = serializers.IntegerField(allow_null=True)
    days = serializers.DictField(
        child=serializers.DictField(child=serializers.IntegerField(allow_null=True))
    )


class ShoppingListItemSerializer(serializers.Serializer):
    name = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2)
    unit = serializers.CharField()
    already_have = serializers.BooleanField()


class MissingIngredientSerializer(serializers.Serializer):
    name = serializers.CharField()
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2)
    unit = serializers.CharField()


class ShoppingListResponseSerializer(serializers.Serializer):
    items = ShoppingListItemSerializer(many=True)
    missing_only = MissingIngredientSerializer(many=True)


class CategoryCountSerializer(serializers.Serializer):
    category = serializers.CharField()
    count = serializers.IntegerField()


class RecentActivitySerializer(serializers.Serializer):
    date = serializers.DateField()
    action = serializers.CharField()
    recipe_id = serializers.IntegerField()
    recipe_name = serializers.CharField()


class DashboardResponseSerializer(serializers.Serializer):
    my_recipes_count = serializers.IntegerField()
    my_avg_rating = serializers.FloatField()
    total_favorites = serializers.IntegerField()
    most_cooked_categories = CategoryCountSerializer(many=True)
    recent_activity = RecentActivitySerializer(many=True)
    top_recipes = RecipeSerializer(many=True)


def serialize_week(user, week):
    monday = week_start(week)
    plans = DailyPlan.objects.filter(
        user=user, date__range=(monday, monday + timedelta(days=6))
    ).prefetch_related("meals__meal_type")
    plan_by_date = {plan.date: plan for plan in plans}
    days = {}
    for index, day_name in enumerate(DAYS):
        day_date = monday + timedelta(days=index)
        daily_plan = plan_by_date.get(day_date)
        meals = {meal: None for meal in MEALS}
        if daily_plan:
            for planned in daily_plan.meals.select_related("meal_type"):
                meal_name = planned.meal_type.meal_type_name.lower()
                if meal_name in meals:
                    meals[meal_name] = planned.recipe_id
        days[day_name] = meals
    return {
        "week": week,
        "daily_kcal_limit": next(
            (
                plan.daily_kcal_limit
                for plan in plans
                if plan.daily_kcal_limit is not None
            ),
            None,
        ),
        "days": days,
    }


def get_visible_recipe(user, recipe_id):
    recipe = get_object_or_404(Recipe.objects.select_related("status"), pk=recipe_id)
    if recipe.status.status_name != "published" and recipe.owner_id != user.id:
        raise NotFound("Nie znaleziono przepisu.")
    return recipe


class MealPlanView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("week", str, OpenApiParameter.QUERY)],
        responses=MealPlanResponseSerializer,
    )
    def get(self, request):
        week = request.query_params.get("week", current_week())
        week_start(week)
        return Response(serialize_week(request.user, week))

    @transaction.atomic
    @extend_schema(
        request=MealPlanInputSerializer, responses=MealPlanResponseSerializer
    )
    def put(self, request):
        input_serializer = MealPlanInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data
        monday = week_start(data["week"])
        daily_limit = data.get("daily_kcal_limit")
        dates = [monday + timedelta(days=index) for index in range(7)]
        existing_plans = DailyPlan.objects.filter(user=request.user, date__in=dates)
        MealPlanner.objects.filter(daily_plan__in=existing_plans).delete()
        for index, day_name in enumerate(DAYS):
            daily_plan, _ = DailyPlan.objects.update_or_create(
                user=request.user,
                date=dates[index],
                defaults={"daily_kcal_limit": daily_limit},
            )
            for meal, recipe_id in data["days"][day_name].items():
                if recipe_id is None:
                    continue
                recipe = get_visible_recipe(request.user, recipe_id)
                meal_type, _ = MealType.objects.get_or_create(meal_type_name=meal)
                MealPlanner.objects.create(
                    daily_plan=daily_plan,
                    recipe=recipe,
                    meal_type=meal_type,
                )
        return Response(serialize_week(request.user, data["week"]))


class MealPlanSlotView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    @extend_schema(
        request=MealPlanPatchSerializer, responses=MealPlanResponseSerializer
    )
    def patch(self, request, day, meal_type):
        if day not in DAYS or meal_type not in MEALS:
            raise serializers.ValidationError("Nieprawidłowy dzień lub typ posiłku.")
        input_serializer = MealPlanPatchSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        week = current_week()
        target_date = week_start(week) + timedelta(days=DAYS.index(day))
        daily_plan, _ = DailyPlan.objects.get_or_create(
            user=request.user, date=target_date
        )
        slot, _ = MealType.objects.get_or_create(meal_type_name=meal_type)
        MealPlanner.objects.filter(daily_plan=daily_plan, meal_type=slot).delete()
        recipe_id = input_serializer.validated_data["recipe_id"]
        if recipe_id is not None:
            recipe = get_visible_recipe(request.user, recipe_id)
            MealPlanner.objects.create(
                daily_plan=daily_plan, meal_type=slot, recipe=recipe
            )
        return Response(serialize_week(request.user, week))


class ShoppingListView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("week", str, OpenApiParameter.QUERY)],
        responses=ShoppingListResponseSerializer,
    )
    def get(self, request):
        week = request.query_params.get("week", current_week())
        monday = week_start(week)
        planned_ingredients = (
            RecipeIngredient.objects.filter(
                recipe__planned_meals__daily_plan__user=request.user,
                recipe__planned_meals__daily_plan__date__range=(
                    monday,
                    monday + timedelta(days=6),
                ),
            )
            .values("ingredient_id", "ingredient__ingredient_name", "unit")
            .annotate(quantity=Sum("quantity"))
        )
        pantry = {
            (row.ingredient_id, row.unit): row.quantity
            for row in Pantry.objects.filter(user=request.user)
        }
        items = []
        missing_only = []
        for row in planned_ingredients:
            required = row["quantity"]
            available = pantry.get((row["ingredient_id"], row["unit"]), Decimal("0"))
            name = row["ingredient__ingredient_name"]
            items.append(
                {
                    "name": name,
                    "quantity": required,
                    "unit": row["unit"],
                    "already_have": available >= required,
                }
            )
            if available < required:
                missing_only.append(
                    {
                        "name": name,
                        "quantity": required - available,
                        "unit": row["unit"],
                    }
                )
        return Response({"items": items, "missing_only": missing_only})


class RecipesByPantryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        parameters=[OpenApiParameter("max_missing", int, OpenApiParameter.QUERY)],
        responses=RecipeSerializer(many=True),
    )
    def get(self, request):
        try:
            max_missing = int(request.query_params.get("max_missing", "0"))
        except ValueError:
            raise serializers.ValidationError(
                {"max_missing": "Podaj liczbę całkowitą."}
            )
        if max_missing < 0:
            raise serializers.ValidationError(
                {"max_missing": "Wartość nie może być ujemna."}
            )

        pantry = {
            (row.ingredient_id, row.unit): row.quantity
            for row in Pantry.objects.filter(user=request.user)
        }
        recipes = Recipe.objects.filter(
            status__status_name="published"
        ).prefetch_related("meal_types", "recipe_ingredients__ingredient", "steps")
        if request.user.is_authenticated:
            recipes = recipes | Recipe.objects.filter(owner=request.user).exclude(
                status__status_name="published"
            ).prefetch_related("meal_types", "recipe_ingredients__ingredient", "steps")

        matched = []
        for recipe in recipes.distinct():
            missing_count = sum(
                pantry.get((item.ingredient_id, item.unit), Decimal("0"))
                < item.quantity
                for item in recipe.recipe_ingredients.all()
            )
            if missing_count <= max_missing:
                matched.append((missing_count, recipe))
        matched.sort(key=lambda result: (result[0], result[1].id))
        return Response(
            RecipeSerializer([recipe for _, recipe in matched], many=True).data
        )


class DashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=DashboardResponseSerializer)
    def get(self, request):
        user_recipes = Recipe.objects.filter(owner=request.user)
        average_rating = Rating.objects.filter(recipe__owner=request.user).aggregate(
            average=Avg("value")
        )["average"]
        category_counts = (
            request.user.daily_plans.values("meals__recipe__meal_types__meal_type_name")
            .annotate(count=Count("meals__id"))
            .order_by("-count")
        )
        most_cooked_categories = [
            {
                "category": row["meals__recipe__meal_types__meal_type_name"],
                "count": row["count"],
            }
            for row in category_counts
            if row["meals__recipe__meal_types__meal_type_name"] is not None
        ]
        top_recipes = (
            user_recipes.annotate(
                average=Avg("ratings__value"), favorites=Count("favourites")
            )
            .order_by("-average", "-favorites", "-id")
            .prefetch_related("meal_types", "recipe_ingredients__ingredient", "steps")[
                :5
            ]
        )
        activity_rows = (
            request.user.daily_plans.filter(meals__isnull=False)
            .values_list("date", "meals__recipe_id", "meals__recipe__name")
            .order_by("-date")[:10]
        )
        activity = [
            {
                "date": planned_date.isoformat(),
                "action": "planned",
                "recipe_id": recipe_id,
                "recipe_name": recipe_name,
            }
            for planned_date, recipe_id, recipe_name in activity_rows
        ]
        return Response(
            {
                "my_recipes_count": user_recipes.count(),
                "my_avg_rating": float(average_rating or 0),
                "total_favorites": Favourite.objects.filter(
                    recipe__owner=request.user
                ).count(),
                "most_cooked_categories": most_cooked_categories,
                "recent_activity": activity,
                "top_recipes": RecipeSerializer(top_recipes, many=True).data,
            }
        )
