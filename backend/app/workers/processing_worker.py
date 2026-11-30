"""Queue consumer for CLARA's feature-specific AI pipelines."""
import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.processing_job import ProcessingJob
from app.services.feature_pipeline import run_feature
from app.services.model_gateway import ModelNotConfigured, ModelGatewayError
from app.services.queue import QueueUnavailable, dequeue_processing_job

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("clara.processing.worker")


def process_one() -> bool:
    job_id = dequeue_processing_job(timeout_seconds=10)
    if job_id is None:
        return False

    with SessionLocal() as db:
        job = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update())
        if job is None:
            logger.warning("Queue item references missing job %s", job_id)
            return True
        if job.status != "queued":
            logger.info("Skipping job %s with status %s", job_id, job.status)
            return True
        job.status = "processing"
        db.commit()
        feature, input_text = job.feature, job.input_text

    try:
        output, metadata = asyncio.run(run_feature(feature, input_text))
        with SessionLocal() as db:
            job = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update())
            if job is None or job.status != "processing":
                return True
            job.output_text = output
            job.result_metadata = metadata
            job.status = "completed"
            job.error_message = None
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
        logger.info("Job %s completed for feature %s", job_id, feature)
    except (ModelNotConfigured, ModelGatewayError, ValueError) as exc:
        with SessionLocal() as db:
            job = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update())
            if job is not None:
                job.status = "failed"
                job.error_message = str(exc)[:2000]
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
        logger.warning("Job %s failed: %s", job_id, exc)
    except Exception:
        logger.exception("Unexpected failure processing job %s", job_id)
        with SessionLocal() as db:
            job = db.scalar(select(ProcessingJob).where(ProcessingJob.id == job_id).with_for_update())
            if job is not None:
                job.status = "failed"
                job.error_message = "Unexpected processing error. Check worker logs; no result was returned."
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
    return True


def main():
    logger.info("CLARA feature processing worker started")
    while True:
        try:
            process_one()
        except QueueUnavailable as exc:
            logger.error("%s; polling will resume", exc)


if __name__ == "__main__":
    main()
