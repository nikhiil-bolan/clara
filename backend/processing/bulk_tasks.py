import asyncio
import io
import logging
from celery import shared_task
from django.core.files.storage import default_storage
from django.utils import timezone
from django.db import transaction
from .bulk_models import BulkBatch, BulkFile
from documents.models import Document, DocumentVersion
from services.feature_pipeline import run_feature

logger = logging.getLogger("clara.bulk")
MAX_CHARS = 200000


def extract_text(path, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    with default_storage.open(path, "rb") as stream:
        raw = stream.read(25 * 1024 * 1024 + 1)
    if len(raw) > 25 * 1024 * 1024:
        raise ValueError("File exceeds the 25 MB limit.")
    if ext in ("txt", "md"):
        text = raw.decode("utf-8-sig")
    elif ext == "docx":
        from docx import Document as DocxDocument
        doc = DocxDocument(io.BytesIO(raw))
        text = "\n\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            text += "\n" + "\n".join(" | ".join(c.text for c in row.cells) for row in table.rows)
    elif ext == "pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > 100:
            raise ValueError("PDF exceeds the 100-page limit.")
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
        if not text.strip():
            raise ValueError("No selectable text found. Scanned PDFs require OCR, which is not enabled in this release.")
    elif ext == "rtf":
        from striprtf.striprtf import rtf_to_text
        text = rtf_to_text(raw.decode("utf-8", errors="replace"))
    else:
        raise ValueError("Unsupported file type. Supported: TXT, DOCX, PDF, RTF and MD.")
    text = text.strip()
    if not text:
        raise ValueError("No readable text was found in this file.")
    if len(text) > MAX_CHARS:
        raise ValueError("Extracted text exceeds the 200,000-character limit.")
    return text


def refresh_batch(batch_id):
    batch = BulkBatch.objects.get(pk=batch_id)
    rows = list(batch.files.all())
    done = sum(f.status == "completed" for f in rows)
    failed = sum(f.status == "failed" for f in rows)
    active = any(f.status in ("queued", "extracting", "processing") for f in rows)
    batch.completed_files, batch.failed_files = done, failed
    if active:
        batch.status = "processing"
    elif failed and done:
        batch.status = "completed_with_errors"
    elif failed:
        batch.status = "failed"
    else:
        batch.status = "completed"
    batch.save(update_fields=["completed_files", "failed_files", "status", "updated_at"])


@shared_task(name="processing.run_bulk_file")
def run_bulk_file(file_id):
    item = BulkFile.objects.select_related("batch", "batch__owner").filter(pk=file_id).first()
    if not item:
        return
    claimed = BulkFile.objects.filter(pk=file_id, status="queued").update(status="extracting")
    if not claimed:
        return
    item.refresh_from_db()
    try:
        source = extract_text(item.file.name, item.original_name)
        with transaction.atomic():
            doc = item.document
            if doc is None:
                doc = Document.objects.create(
                    owner=item.batch.owner,
                    title=item.original_name[:240],
                    original_text=source,
                    current_text=source,
                    character_count=len(source),
                )
                DocumentVersion.objects.create(document=doc, version_number=1, title=doc.title, content=source, character_count=len(source))
            elif not doc.versions.exists():
                DocumentVersion.objects.create(document=doc, version_number=1, title=doc.title, content=doc.current_text or source, character_count=doc.character_count)
            item.document = doc
            item.extracted_characters = len(source)
            item.status = "processing"
            item.save(update_fields=["document", "extracted_characters", "status"])

        detector_metadata = None
        humanizer_metadata = None
        output = None
        stage_errors = {}
        if item.batch.action in ("detect", "both"):
            try:
                _, detector_metadata = asyncio.run(run_feature("ai_detector", source))
            except Exception as exc:
                stage_errors["detection"] = str(exc)[:500]
        if item.batch.action in ("humanize", "both"):
            try:
                output, humanizer_metadata = asyncio.run(run_feature("ai_remover", source))
            except Exception as exc:
                stage_errors["humanization"] = str(exc)[:500]
        else:
            output = None
        item.result_text = output
        item.result_metadata = {
            "requested_action": item.batch.action,
            "detection": detector_metadata,
            "humanization": humanizer_metadata,
            "stage_errors": stage_errors,
        }
        item.status = "failed" if stage_errors else "completed"
        item.completed_at = timezone.now()
        item.error_message = "; ".join(f"{stage.title()} failed: {message}" for stage, message in stage_errors.items()) or None
        item.save(update_fields=["result_text", "result_metadata", "status", "completed_at", "error_message"])
    except Exception as exc:
        logger.exception("Bulk file %s failed", file_id)
        item.status = "failed"
        item.error_message = str(exc)[:1000]
        item.completed_at = timezone.now()
        item.save(update_fields=["status", "error_message", "completed_at"])
    finally:
        refresh_batch(item.batch_id)


@shared_task(name="processing.run_bulk_humanize")
def run_bulk_humanize(file_id):
    item = BulkFile.objects.select_related("batch", "batch__owner").filter(pk=file_id).first()
    if not item or not item.document_id:
        return
    claimed = BulkFile.objects.filter(pk=file_id, status="queued").update(status="processing", operation="humanize", error_message=None)
    if not claimed:
        return
    item.refresh_from_db()
    try:
        source = item.document.current_text or ""
        output, metadata = asyncio.run(run_feature("ai_remover", source))
        item.result_text = output
        previous_metadata = item.result_metadata or {}
        item.result_metadata = {**previous_metadata, "humanization": metadata}
        item.status = "completed"
        item.completed_at = timezone.now()
        item.save(update_fields=["result_text", "result_metadata", "status", "completed_at"])
    except Exception as exc:
        logger.exception("Bulk humanize %s failed", file_id)
        item.status = "failed"
        item.error_message = str(exc)[:1000]
        item.completed_at = timezone.now()
        item.save(update_fields=["status", "error_message", "completed_at"])
    finally:
        refresh_batch(item.batch_id)
