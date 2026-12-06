from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
import re
from .models import ProcessingJob
from .serializers import ProcessingCreateSerializer,ProcessingJobSerializer
from documents.models import Document
from .tasks import run_processing_job
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def create_job(request):
    if request.method == "GET":
        qs=ProcessingJob.objects.filter(document__owner=request.user)
        doc_id=request.query_params.get("document_id")
        if doc_id: qs=qs.filter(document_id=doc_id)
        try: limit=min(max(int(request.query_params.get("limit",20)),1),100)
        except ValueError: limit=20
        return Response(ProcessingJobSerializer(qs.order_by("-created_at")[:limit],many=True).data)
    s=ProcessingCreateSerializer(data=request.data); s.is_valid(raise_exception=True); data=s.validated_data
    doc=Document.objects.filter(pk=data["document_id"],owner=request.user).first()
    if doc is None:return Response({"detail":"Document not found"},status=404)
    limit = 5000 if request.user.plan == "pro" else 700
    word_count = len(re.findall(r"\\S+", data["input_text"]))
    if word_count > limit:
        return Response({"detail": f"This {request.user.plan.title()} operation allows up to {limit:,} words. Your text contains {word_count:,} words. Nothing was processed."}, status=400)
    job=ProcessingJob.objects.create(document=doc,feature=data["feature"],status="queued",input_text=data["input_text"])
    try: run_processing_job.delay(str(job.id))
    except Exception:
        job.status="failed"; job.error_message="Processing queue unavailable; no inference was performed."; job.save(update_fields=["status","error_message"])
        return Response({"detail":"Processing queue is unavailable. The job was recorded as failed; retry later."},status=503)
    return Response(ProcessingJobSerializer(job).data,status=202)
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_job(request,job_id):
    job=ProcessingJob.objects.filter(pk=job_id,document__owner=request.user).first()
    if job is None:return Response({"detail":"Processing job not found"},status=404)
    return Response(ProcessingJobSerializer(job).data)
