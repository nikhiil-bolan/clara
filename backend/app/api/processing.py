from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.document import Document
from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.schemas.processing import ProcessingJobCreate, ProcessingJobRead
from app.services.queue import QueueUnavailable, enqueue_processing_job

router = APIRouter(prefix="/api/v1/processing/jobs", tags=["AI Processing"])


@router.post("", response_model=ProcessingJobRead, status_code=status.HTTP_202_ACCEPTED)
def create_processing_job(
    payload: ProcessingJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    document = db.scalar(select(Document).where(
        Document.id == payload.document_id,
        Document.owner_id == current_user.id,
    ))
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    job = ProcessingJob(
        document_id=document.id,
        feature=payload.feature,
        status="queued",
        input_text=payload.input_text,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    try:
        enqueue_processing_job(job.id)
    except QueueUnavailable:
        job.status = "failed"
        job.error_message = "Processing queue unavailable; no inference was performed."
        db.commit()
        db.refresh(job)
        raise HTTPException(
            status_code=503,
            detail="Processing queue is unavailable. The job was recorded as failed; retry later.",
        )

    return job


@router.get("", response_model=list[ProcessingJobRead])
def list_processing_jobs(
    document_id: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(ProcessingJob)
        .join(Document, ProcessingJob.document_id == Document.id)
        .where(Document.owner_id == current_user.id)
    )
    if document_id is not None:
        statement = statement.where(ProcessingJob.document_id == document_id)
    return db.scalars(statement.order_by(ProcessingJob.created_at.desc()).limit(limit)).all()


@router.get("/{job_id}", response_model=ProcessingJobRead)
def get_processing_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job = db.scalar(
        select(ProcessingJob)
        .join(Document, ProcessingJob.document_id == Document.id)
        .where(ProcessingJob.id == job_id, Document.owner_id == current_user.id)
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Processing job not found")
    return job
