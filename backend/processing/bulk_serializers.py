from rest_framework import serializers
from .bulk_models import BulkBatch, BulkFile

class BulkFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = BulkFile
        fields = ['id','document_id','original_name','relative_path','status','operation','extracted_characters','retry_count','result_text','result_metadata','error_message','created_at','completed_at']

class BulkBatchSerializer(serializers.ModelSerializer):
    files = BulkFileSerializer(many=True, read_only=True)
    progress_percent = serializers.SerializerMethodField()
    class Meta:
        model = BulkBatch
        fields = ['id','action','status','total_files','completed_files','failed_files','progress_percent','created_at','updated_at','files']
    def get_progress_percent(self, obj):
        if not obj.total_files: return 0
        return round((obj.completed_files + obj.failed_files) * 100 / obj.total_files)
