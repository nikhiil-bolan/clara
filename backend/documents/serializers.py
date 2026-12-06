from rest_framework import serializers
from .models import Document, DocumentVersion
MAX_DOCUMENT_CHARACTERS = 200_000
class DocumentCreateSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=240)
    content = serializers.CharField(required=False, allow_blank=True, max_length=MAX_DOCUMENT_CHARACTERS, default="")
    def validate_title(self, value):
        value = value.strip()
        if not value: raise serializers.ValidationError("Document title cannot be blank")
        return value
class DocumentUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=1, max_length=240, required=False)
    content = serializers.CharField(max_length=MAX_DOCUMENT_CHARACTERS, required=False, allow_blank=True, allow_null=False)
    def validate_title(self, value):
        value=value.strip()
        if not value: raise serializers.ValidationError("Document title cannot be blank")
        return value
class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model=Document; fields=["id","title","current_text","character_count","created_at","updated_at"]
class DocumentVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model=DocumentVersion; fields=["id","version_number","title","content","character_count","created_at"]
