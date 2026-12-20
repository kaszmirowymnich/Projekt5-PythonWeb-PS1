from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db.models import Q
from decimal import Decimal

class Pantry(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="pantry_items")
    ingredient = models.ForeignKey("recipes.Ingredient", on_delete=models.PROTECT, related_name="pantry_items")
    ##>= 0 (CHECK w bazie)
    quantity = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    ##równe Ingredient.unit (sprawdzane w serializerze)
    unit = models.CharField(max_length=10)  

    class Meta:
        verbose_name_plural = "pantry"
        constraints = [
            models.UniqueConstraint(fields=["user", "ingredient"], name="uniq_pantry_user_ingredient"),
            models.CheckConstraint(condition=Q(quantity__gte=0), name="pantry_qty_gte_0")]


class DailyPlan(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_plans")
    date = models.DateField()
    ##NULL = brak limitu, a jeśli jest ustawiony to > 0 (CHECK w bazie)
    daily_kcal_limit = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)]) 

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "date"], name="uniq_dailyplan_user_date"),
            models.CheckConstraint(
                condition=Q(daily_kcal_limit__isnull=True) | Q(daily_kcal_limit__gt=0),
                name="dailyplan_limit_null_or_gt_0")]


class MealPlanner(models.Model):
    daily_plan = models.ForeignKey(DailyPlan, on_delete=models.CASCADE, related_name="meals")
    recipe = models.ForeignKey("recipes.Recipe", on_delete=models.PROTECT, related_name="planned_meals")
    meal_type = models.ForeignKey("recipes.MealType", on_delete=models.PROTECT, related_name="planned_meals")
    ##> 0 (CHECK w bazie)
    servings = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(servings__gt=0), name="mealplanner_servings_gt_0"),
            models.UniqueConstraint(
                fields=["daily_plan", "meal_type", "recipe"], name="uniq_meal_per_slot")]


class ShoppingList(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="shopping_items")
    ingredient = models.ForeignKey("recipes.Ingredient", on_delete=models.PROTECT, related_name="shopping_items")
    ##> 0 (CHECK w bazie), przy 2 miejscach po przecinku najmniejsza wartość to 0.01
    quantity = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    unit = models.CharField(max_length=10)
    is_purchased = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "ingredient"], name="uniq_shopping_user_ingredient"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="shopping_qty_gt_0")]
