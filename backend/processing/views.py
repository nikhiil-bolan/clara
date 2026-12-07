import asyncio
import re

from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle

from .models import ProcessingJob
from .serializers import ProcessingCreateSerializer, ProcessingJobSerializer
from .tasks import run_processing_job
from documents.models import Document
from services.feature_pipeline import run_feature
from services.model_gateway import ModelNotConfigured, ModelGatewayError
from django.conf import settings

WORD_LIMITS = {"guest": 250, "free": 700, "pro": 5000}


def count_words(value: str) -> int:
    return len(re.findall(r"\S+", value))


class GuestAIThrottle(ScopedRateThrottle):
    scope = "guest_ai"

class AuthenticatedProcessingThrottle(ScopedRateThrottle):
    scope = "authenticated_processing"

class ProcessingReadThrottle(ScopedRateThrottle):
    scope = "processing_read"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([GuestAIThrottle])
def guest_process(request):
    feature = request.data.get("feature")
    input_text = request.data.get("input_text")
    if feature not in {"ai_detector", "ai_remover", "human_language_rewrite", "vocabulary_enhance"}:
        return Response({"detail": "Choose a supported CLARA operation."}, status=400)
    if not isinstance(input_text, str) or not input_text.strip():
        return Response({"detail": "Enter text before starting the operation."}, status=400)
    words = count_words(input_text)
    if words > WORD_LIMITS["guest"]:
        return Response({"detail": f"Guest operations allow up to 250 words. Your text contains {words:,} words."}, status=400)
    try:
        output, metadata = asyncio.run(run_feature(feature, input_text))
    except ModelNotConfigured:
        return Response({"detail": "Guest processing is temporarily unavailable. Please try again later."}, status=503)
    except (ModelGatewayError, ValueError) as exc:
        return Response({"detail": str(exc)}, status=502)
    return Response({
        "feature": feature,
        "status": "completed",
        "word_count": words,
        "output_text": output,
        "result_metadata": metadata,
        "guest": True,
        "notice": "Guest results are not saved to an account. Create an account to save your work and access your history.",
    })


guest_process.throttle_scope = "guest_ai"

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([AuthenticatedProcessingThrottle])
def create_job(request):
    if request.method == "GET":
        qs = ProcessingJob.objects.filter(document__owner=request.user)
        doc_id = request.query_params.get("document_id")
        if doc_id:
            qs = qs.filter(document_id=doc_id)
        try:
            limit = min(max(int(request.query_params.get("limit", 20)), 1), 100)
        except ValueError:
            limit = 20
        return Response(ProcessingJobSerializer(qs.order_by("-created_at")[:limit], many=True).data)

    serializer = ProcessingCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    doc = Document.objects.filter(pk=data["document_id"], owner=request.user).first()
    if doc is None:
        return Response({"detail": "Document not found"}, status=404)

    plan = request.user.plan if request.user.plan in {"free", "pro", "plus"} else "free"
    limit = settings.CLARA_PLUS_WORD_LIMIT if plan == "plus" else WORD_LIMITS[plan]
    if limit <= 0 or (plan == "plus" and limit <= WORD_LIMITS["pro"]):
        return Response({"detail": "Your plan entitlements are not configured. Please contact support."}, status=503)
    words = count_words(data["input_text"])
    if words > limit:
        return Response({"detail": f"This {plan.title()} operation allows up to {limit:,} words. Your text contains {words:,} words. Nothing was processed."}, status=400)

    job = ProcessingJob.objects.create(document=doc, feature=data["feature"], status="queued", input_text=data["input_text"])
    try:
        run_processing_job.delay(str(job.id))
    except Exception:
        job.status = "failed"
        job.error_message = "Processing queue unavailable; no inference was performed."
        job.save(update_fields=["status", "error_message"])
        return Response({"detail": "Processing queue is unavailable. The job was recorded as failed; retry later."}, status=503)
    return Response(ProcessingJobSerializer(job).data, status=202)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@throttle_classes([ProcessingReadThrottle])
def get_job(request, job_id):
    job = ProcessingJob.objects.filter(pk=job_id, document__owner=request.user).first()
    if job is None:
        return Response({"detail": "Processing job not found"}, status=404)
    return Response(ProcessingJobSerializer(job).data)
