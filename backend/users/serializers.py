from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import User
from .services.key_service import encrypt_api_key, plaintext_last4


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password2 = serializers.CharField(write_only=True, label="Confirm password")

    class Meta:
        model = User
        fields = ["id", "username", "email", "password", "password2"]

    def validate(self, attrs: dict) -> dict:
        if attrs["password"] != attrs.pop("password2"):
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        return attrs

    def create(self, validated_data: dict) -> User:
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )


class UserProfileSerializer(serializers.ModelSerializer):
    """
    Safe read serializer — never exposes encrypted fields or plaintext keys.
    """
    alpaca_key_is_set = serializers.BooleanField(read_only=True)
    claude_key_is_set = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "alpaca_key_is_set", "claude_key_is_set", "created_at"]
        read_only_fields = fields


class ApiKeyUpdateSerializer(serializers.Serializer):
    """
    Write-only serializer for updating encrypted API keys.
    Keys are encrypted before being stored — never returned in any response.
    """
    alpaca_api_key = serializers.CharField(write_only=True, required=False, allow_blank=True)
    alpaca_secret_key = serializers.CharField(write_only=True, required=False, allow_blank=True)
    claude_api_key = serializers.CharField(write_only=True, required=False, allow_blank=True)

    def update(self, instance: User, validated_data: dict) -> User:
        if "alpaca_api_key" in validated_data:
            instance.alpaca_api_key_encrypted = encrypt_api_key(validated_data["alpaca_api_key"])
        if "alpaca_secret_key" in validated_data:
            instance.alpaca_secret_key_encrypted = encrypt_api_key(validated_data["alpaca_secret_key"])
        if "claude_api_key" in validated_data:
            instance.claude_api_key_encrypted = encrypt_api_key(validated_data["claude_api_key"])
        instance.save(update_fields=[
            "alpaca_api_key_encrypted",
            "alpaca_secret_key_encrypted",
            "claude_api_key_encrypted",
            "updated_at",
        ])
        return instance

    def to_representation(self, instance: User) -> dict:
        """Return only key-set status — never the keys themselves."""
        return {
            "alpaca_key_is_set": instance.alpaca_key_is_set,
            "alpaca_key_last4": plaintext_last4(instance.alpaca_api_key_encrypted),
            "claude_key_is_set": instance.claude_key_is_set,
        }
