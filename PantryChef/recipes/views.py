from django.db.models import Avg, Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from .models import Favourite, Rating, Recipe, Status
from .normalization import canonical_meal_type
from .serializers import RecipeSerializer
from .validation import validate_status_change


class RatingSummarySerializer(serializers.Serializer):
    average = serializers.FloatField()
    count = serializers.IntegerField()


class UserRatingSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)


class RecipeListCreateView(generics.ListCreateAPIView):
    serializer_class = RecipeSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    def get_queryset(self):
        queryset = Recipe.objects.select_related("owner", "status").prefetch_related(
            "meal_types", "recipe_ingredients__ingredient", "steps"
        )
        if not self.request.user.is_authenticated:
            queryset = queryset.filter(status__status_name="published")
        elif self.request.user.role.role_name != "admin":
            queryset = queryset.filter(
                Q(status__status_name="published") | Q(owner=self.request.user)
            )

        search = self.request.query_params.get("search")
        category = self.request.query_params.get("category")
        ingredient = self.request.query_params.get("ingredient")
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )
        if category:
            queryset = queryset.filter(
                meal_types__meal_type_name__iexact=canonical_meal_type(category)
            )
        if ingredient:
            queryset = queryset.filter(
                recipe_ingredients__ingredient__ingredient_name__icontains=ingredient
            )

        sort = self.request.query_params.get("sort", "newest")
        if sort == "rating":
            queryset = queryset.annotate(average_rating=Avg("ratings__value")).order_by(
                "-average_rating", "-id"
            )
        elif sort == "popular":
            queryset = queryset.annotate(favorite_count=Count("favourites")).order_by(
                "-favorite_count", "-id"
            )
        else:
            queryset = queryset.order_by("-id")
        return queryset.distinct()

    def perform_create(self, serializer):
        serializer.save()


class RecipeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = RecipeSerializer

    def get_queryset(self):
        queryset = Recipe.objects.select_related("owner", "status").prefetch_related(
            "meal_types", "recipe_ingredients__ingredient", "steps"
        )
        if self.request.user.is_authenticated:
            if self.request.user.role.role_name == "admin":
                return queryset
            return queryset.filter(
                Q(status__status_name="published") | Q(owner=self.request.user)
            )
        return queryset.filter(status__status_name="published")

    def get_permissions(self):
        if self.request.method in ("PUT", "PATCH", "DELETE"):
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not self._can_manage(instance, request.user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied(
                "Tylko autor może edytować ten przepis."
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not self._can_delete(instance, request.user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied(
                "Tylko autor lub administrator może usunąć ten przepis."
            )
        return super().destroy(request, *args, **kwargs)

    @staticmethod
    def _can_manage(recipe, user):
        return recipe.owner_id == user.id

    @staticmethod
    def _can_delete(recipe, user):
        return (
            recipe.owner_id == user.id
            or user.role.role_name == "admin"
        )

    def perform_update(self, serializer):
        if not self._can_manage(serializer.instance, self.request.user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied(
                "Tylko autor może edytować ten przepis."
            )
        serializer.save()

    def perform_destroy(self, instance):
        if not self._can_delete(instance, self.request.user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied(
                "Tylko autor lub administrator może usunąć ten przepis."
            )
        instance.delete()


class PublishRecipeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    class InputSerializer(serializers.Serializer):
        is_published = serializers.BooleanField(required=False)
        status = serializers.ChoiceField(
            choices=("published", "rejected", "draft"), required=False
        )

        def validate(self, attrs):
            if "is_published" in attrs and "status" in attrs:
                raise serializers.ValidationError(
                    "Podaj tylko jedno z pól: is_published lub status."
                )
            if not attrs:
                raise serializers.ValidationError(
                    "Podaj is_published lub status."
                )
            return attrs

    @extend_schema(request=InputSerializer, responses=RecipeSerializer)
    def patch(self, request, pk):
        if request.user.role.role_name != "admin":
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Tylko administrator może zmienić status przepisu.")
        recipe = get_object_or_404(Recipe, pk=pk)
        input_serializer = self.InputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        status_name = input_serializer.validated_data.get("status")
        if status_name is None:
            status_name = (
                "published"
                if input_serializer.validated_data["is_published"]
                else "draft"
            )
        validate_status_change(request.user, status_name, recipe.owner_id)
        recipe.status, _ = Status.objects.get_or_create(status_name=status_name)
        recipe.save(update_fields=["status"])
        return Response(RecipeSerializer(recipe).data)


class RecipeRatingView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    class InputSerializer(serializers.Serializer):
        rating = serializers.IntegerField(min_value=1, max_value=5)

    @extend_schema(responses=RatingSummarySerializer)
    def get(self, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        summary = recipe.ratings.aggregate(average=Avg("value"), count=Count("id"))
        return Response(
            {
                "average": float(summary["average"] or 0),
                "count": summary["count"],
            }
        )

    @extend_schema(request=InputSerializer, responses={204: None})
    def put(self, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        input_serializer = self.InputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        Rating.objects.update_or_create(
            user=request.user,
            recipe=recipe,
            defaults={"value": input_serializer.validated_data["rating"]},
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserRecipeRatingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses=UserRatingSerializer)
    def get(self, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        rating = Rating.objects.filter(user=request.user, recipe=recipe).first()
        if rating is None:
            from rest_framework.exceptions import NotFound

            raise NotFound("Nie oceniono jeszcze tego przepisu.")
        return Response({"rating": rating.value})


class FavoriteView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        Favourite.objects.get_or_create(user=request.user, recipe=recipe)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, pk):
        recipe = get_object_or_404(Recipe, pk=pk)
        Favourite.objects.filter(user=request.user, recipe=recipe).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserFavoritesView(generics.ListAPIView):
    serializer_class = RecipeSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return (
            Recipe.objects.filter(favourites__user=self.request.user)
            .select_related("owner", "status")
            .prefetch_related("meal_types", "recipe_ingredients__ingredient", "steps")
        )


class TopRecipesView(generics.ListAPIView):
    serializer_class = RecipeSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        sort_by = self.request.query_params.get("by", "rating")
        if sort_by not in {"rating", "popularity"}:
            raise serializers.ValidationError(
                {"by": "Dozwolone wartości: rating, popularity."}
            )
        queryset = (
            Recipe.objects.filter(status__status_name="published")
            .select_related("owner", "status")
            .prefetch_related("meal_types", "recipe_ingredients__ingredient", "steps")
        )
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(
                meal_types__meal_type_name__iexact=canonical_meal_type(category)
            )
        if sort_by == "rating":
            queryset = queryset.annotate(score=Avg("ratings__value")).order_by(
                "-score", "-id"
            )
        else:
            queryset = queryset.annotate(score=Count("favourites")).order_by(
                "-score", "-id"
            )
        try:
            limit = int(self.request.query_params.get("limit", "10"))
        except ValueError:
            raise serializers.ValidationError(
                {"limit": "Limit musi być liczbą całkowitą."}
            )
        if not 1 <= limit <= 100:
            raise serializers.ValidationError(
                {"limit": "Limit musi mieścić się w zakresie 1-100."}
            )
        return queryset.distinct()[:limit]
