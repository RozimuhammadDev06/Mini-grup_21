import re

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from core.models import User

PHONE_RE = re.compile(r"^\+998\d{9}$")
LANGUAGES = ("uz", "ru", "en")


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Joriy parol noto'g'ri.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "Yangi parollar mos kelmadi."})
        if attrs["new_password"] == attrs["old_password"]:
            raise serializers.ValidationError({"new_password": "Yangi parol joriy paroldan farq qilishi kerak."})
        validate_password(attrs["new_password"], self.context["request"].user)
        return attrs

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()
        return user


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id", "username", "phone", "email", "first_name", "last_name", "avatar_url", "language",
            "role", "customer_type", "is_phone_verified", "created_at",
        ]
        read_only_fields = ["id", "username", "role", "customer_type", "is_phone_verified", "created_at"]
        extra_kwargs = {
            "phone": {"required": False, "allow_null": True, "allow_blank": True},
            "email": {"required": False, "allow_null": True, "allow_blank": True},
            "avatar_url": {"required": False, "allow_blank": True},
        }

    def validate_phone(self, value):
        if not value:
            return None
        value = value.strip()
        if not PHONE_RE.match(value):
            raise serializers.ValidationError("Telefon raqami +998XXXXXXXXX ko'rinishida bo'lishi kerak.")
        if User.objects.filter(phone=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Bu telefon raqami allaqachon band.")
        return value

    def validate_email(self, value):
        if not value:
            return None
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Bu email allaqachon band.")
        return value

    def validate_language(self, value):
        if value not in LANGUAGES:
            raise serializers.ValidationError("Til quyidagilardan biri bo'lishi kerak: uz, ru, en.")
        return value

    def update(self, instance, validated_data):
        if "phone" in validated_data and validated_data["phone"] != instance.phone:
            validated_data["is_phone_verified"] = False
        return super().update(instance, validated_data)
    