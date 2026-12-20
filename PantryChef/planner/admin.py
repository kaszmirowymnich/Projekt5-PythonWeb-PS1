from django.contrib import admin
from .models import Pantry, DailyPlan, MealPlanner, ShoppingList

for model in (Pantry, DailyPlan, MealPlanner, ShoppingList):
    admin.site.register(model)