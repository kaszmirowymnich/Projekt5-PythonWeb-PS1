from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import CurrentUserView, RegistrationView

urlpatterns = [
    path("users/register", RegistrationView.as_view(), name="user-register"),
    path("token", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("token/refresh", TokenRefreshView.as_view(), name="token-refresh"),
    path("users/me", CurrentUserView.as_view(), name="user-me"),
]
