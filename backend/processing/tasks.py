import asyncio, logging
from celery import shared_task
from django.utils import timezone
from django.db import transaction
from .models import ProcessingJob
from services.feature_pipeline import run_feature
from services.model_gateway import ModelNotConfigured, ModelGatewayError
logger=logging.getLogger("clara.processing.worker")
@shared_task(bind=True, autoretry_for=(), name="processing.run_job")
def run_processing_job(self, job_id):
    job=ProcessingJob.objects.filter(pk=job_id).first()
    if job is None or job.status!="queued": return
    updated=ProcessingJob.objects.filter(pk=job_id,status="queued").update(status="processing")
    if not updated: return
    try:
        output, metadata=asyncio.run(run_feature(job.feature,job.input_text))
        ProcessingJob.objects.filter(pk=job_id,status="processing").update(output_text=output,result_metadata=metadata,status="completed",error_message=None,completed_at=timezone.now())
    except (ModelNotConfigured,ModelGatewayError,ValueError) as exc:
        ProcessingJob.objects.filter(pk=job_id).update(status="failed",error_message=str(exc)[:2000],completed_at=timezone.now())
        logger.warning("Job %s failed: %s",job_id,exc)
    except Exception:
        logger.exception("Unexpected failure processing job %s",job_id)
        ProcessingJob.objects.filter(pk=job_id).update(status="failed",error_message="Unexpected processing error. Check worker logs; no result was returned.",completed_at=timezone.now())

# Register bulk-processing Celery tasks during app autodiscovery.
from . import bulk_tasks  # noqa: E402,F401
