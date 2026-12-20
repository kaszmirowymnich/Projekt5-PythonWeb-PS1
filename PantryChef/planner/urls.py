from django.urls import path

from .views import (
    DashboardView,
    MealPlanSlotView,
    MealPlanView,
    PantryView,
    RecipesByPantryView,
    ShoppingListView,
)

urlpatterns = [
    path("pantry", PantryView.as_view(), name="pantry"),
    path("meal-planner", MealPlanView.as_view(), name="meal-plan"),
    path(
        "meal-planner/<str:day>/<str:meal_type>",
        MealPlanSlotView.as_view(),
        name="meal-plan-slot",
    ),
    path("shopping-list", ShoppingListView.as_view(), name="shopping-list"),
    path("recipes/by-pantry", RecipesByPantryView.as_view(), name="recipes-by-pantry"),
    path("dashboard", DashboardView.as_view(), name="dashboard"),
]
