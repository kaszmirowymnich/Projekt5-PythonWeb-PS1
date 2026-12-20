from django.contrib import admin
from .models import (Status, MealType, Tag, Ingredient, Recipe,
                     RecipeStep, RecipeIngredient, Rating, Favourite)

for model in (Status, MealType, Tag, Ingredient, Recipe, RecipeStep, RecipeIngredient, Rating, Favourite):
    admin.site.register(model)