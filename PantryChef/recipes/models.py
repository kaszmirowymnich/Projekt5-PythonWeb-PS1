from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db.models import Q
from decimal import Decimal

class Status(models.Model):
    status_name = models.CharField(max_length=30, unique=True)
    ##draft/pending/published/rejected
    def __str__(self):
        return self.status_name
    class Meta:
        verbose_name_plural = "statuses"


class MealType(models.Model):
    meal_type_name = models.CharField(max_length=40, unique=True)  
    ##śniadanie, obiad, kolacja, deser, przekąska
    def __str__(self):
        return self.meal_type_name


class Tag(models.Model):
    tag_name = models.CharField(max_length=50, unique=True)  # zupa, wegańskie, bezglutenowe, słodkie, słone itp.

    def __str__(self):
        return self.tag_name


class Ingredient(models.Model):
    class KcalSource(models.TextChoices):
        NONE = "none", "brak"
        MANUAL = "manual", "ręcznie"
        API = "api", "API"
        AI_ESTIMATE = "ai_estimate", "estymacja AI"

    ingredient_name = models.CharField(max_length=100, unique=True)
    unit = models.CharField(max_length=10)
    ##jednostki g, mg, l
    kcal_per_100g = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)])
    
    kcal_source = models.CharField(
        max_length=20, choices=KcalSource.choices, default=KcalSource.NONE)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(kcal_per_100g__isnull=True) | Q(kcal_per_100g__gte=0),
                name="ingredient_kcal_gte_0")]

    def __str__(self):
        return self.ingredient_name

class Recipe(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recipes")
    
    status = models.ForeignKey(Status, on_delete=models.PROTECT, related_name="recipes")
    name = models.CharField(max_length=150)
    description = models.TextField()
    ##czas w minutach
    ##walidator > 0 bo PositiveIntegerField przepuszcza 0 a oczekiwane >0
    preparation_time = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    servings_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    ##tabele pośrednie RECIPE_MEAL_TYPE i RECIPE_TAG Django tworzy automatycznie
    meal_types = models.ManyToManyField(MealType, blank=True, related_name="recipes")
    tags = models.ManyToManyField(Tag, blank=True, related_name="recipes")
    ingredients = models.ManyToManyField(
        Ingredient, through="RecipeIngredient", related_name="recipes")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(preparation_time__gt=0), name="recipe_prep_time_gt_0"),
            models.CheckConstraint(condition=Q(servings_number__gt=0), name="recipe_servings_gt_0")]

    def __str__(self):
        return self.name


class RecipeStep(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="steps")
    ##numeracja od 1 (CHECK w bazie >= 1)
    step_number = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    description = models.TextField()

    class Meta:
        ordering = ["step_number"]
        constraints = [
            models.UniqueConstraint(fields=["recipe", "step_number"], name="uniq_recipe_step_number"),
            models.CheckConstraint(condition=Q(step_number__gte=1), name="step_number_gte_1")]


class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="recipe_ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="recipe_ingredients")
    ##> 0 (CHECK w bazie) przy 2 miejscach po przecinku najmniejsza wartość to 0.01
    quantity = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    ##z załozenia ma być równe Ingredient.unit (sprawdzane w serializerze)
    unit = models.CharField(max_length=10) 

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["recipe", "ingredient"], name="uniq_recipe_ingredient"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="recipe_ingredient_qty_gt_0")]


class Rating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="ratings")
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="ratings")
    value = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="uniq_rating_user_recipe"),
            models.CheckConstraint(
                condition=Q(value__gte=1) & Q(value__lte=5), name="rating_value_1_5")]


class Favourite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites")
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="favourites")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "recipe"], name="uniq_favourite_user_recipe")]
