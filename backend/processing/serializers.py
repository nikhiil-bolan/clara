from rest_framework import serializers
from django.conf import settings
from .models import ProcessingJob
FEATURES={"ai_detector","ai_remover","human_language_rewrite","vocabulary_enhance"}
class ProcessingCreateSerializer(serializers.Serializer):
    feature=serializers.ChoiceField(choices=sorted(FEATURES))
    document_id=serializers.UUIDField()
    input_text=serializers.CharField(min_length=1,max_length=settings.MAX_PROCESSING_INPUT_CHARACTERS,trim_whitespace=False)
class ProcessingJobSerializer(serializers.ModelSerializer):
    class Meta:
        model=ProcessingJob; fields=["id","document_id","feature","status","input_text","output_text","result_metadata","error_message","created_at","completed_at"]
