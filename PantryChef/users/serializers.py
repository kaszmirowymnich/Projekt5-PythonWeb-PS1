from rest_framework import serializers

from .models import User


class RegistrationSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="display_name", max_length=50)
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["username", "email", "password"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="display_name", read_only=True)

    class Meta:
        model = User
        fields = ["username", "email"]
