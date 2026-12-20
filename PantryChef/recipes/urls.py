from django.urls import path

from .views import (
    FavoriteView,
    PublishRecipeView,
    RecipeDetailView,
    RecipeListCreateView,
    RecipeRatingView,
    TopRecipesView,
    UserFavoritesView,
    UserRecipeRatingView,
)

urlpatterns = [
    path("recipes", RecipeListCreateView.as_view(), name="recipe-list-create"),
    path("recipes/top", TopRecipesView.as_view(), name="recipe-top"),
    path(
        "recipes/<int:pk>/publish", PublishRecipeView.as_view(), name="recipe-publish"
    ),
    path("recipes/<int:pk>/rating", RecipeRatingView.as_view(), name="recipe-rating"),
    path(
        "recipes/<int:pk>/user_rating",
        UserRecipeRatingView.as_view(),
        name="recipe-user-rating",
    ),
    path("recipes/<int:pk>/favorite", FavoriteView.as_view(), name="recipe-favorite"),
    path("recipes/<int:pk>", RecipeDetailView.as_view(), name="recipe-detail"),
    path("users/me/favorites", UserFavoritesView.as_view(), name="user-favorites"),
]
