from rest_framework import serializers
from .models import User
class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=320)
    password = serializers.CharField(min_length=12, max_length=128, write_only=True, trim_whitespace=False)
    display_name = serializers.CharField(min_length=1, max_length=120, allow_null=True, required=False, allow_blank=False)
    def validate_email(self, value): return value.strip().lower()
    def validate_password(self, value):
        if value.strip().lower() in {"password1234", "qwerty123456", "123456789012"}: raise serializers.ValidationError("Choose a less predictable password")
        return value
class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=320)
    password = serializers.CharField(min_length=1, max_length=128, write_only=True, trim_whitespace=False)
class RefreshSerializer(serializers.Serializer): refresh_token = serializers.CharField(min_length=32, max_length=200)
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "display_name", "status", "plan", "created_at"]
