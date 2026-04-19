# INTERVIEW TALKING POINT: Explicit field allowlist on UserUpdateSerializer
# prevents mass-assignment — role/is_staff are not in writable_fields.

from rest_framework import serializers
from .models import CustomUser


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ["id", "email", "first_name", "last_name", "role", "date_joined"]
        read_only_fields = ["id", "role", "date_joined"]


class UserUpdateSerializer(serializers.ModelSerializer):
    """
    INTERVIEW TALKING POINT: Only first_name and last_name are writable.
    Even if the client POSTs {"role": "ADMIN", "is_staff": true}, those
    fields are silently ignored because they are not in the Meta.fields list.
    This is the correct way to prevent mass-assignment in DRF.
    """
    class Meta:
        model = CustomUser
        fields = ["first_name", "last_name"]


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = CustomUser
        fields = ["email", "password", "first_name", "last_name"]

    def create(self, validated_data):
        return CustomUser.objects.create_user(**validated_data)
