# CLARA Phase 4 — Processing Job Infrastructure

Cumulative backend update: includes Phases 1–3 plus authenticated processing-job
submission, Redis queueing and job status/result retrieval.

## Install
Stop Uvicorn with Ctrl+C. Back up the backend, then merge this package's
`backend` folder into the existing project `backend` folder. Keep root `.env`
and Docker volumes.

```powershell
Copy-Item backend backend_backup_phase4 -Recurse
# Extract ZIP and copy its backend folder contents into existing backend.
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
uvicorn app.main:app --reload
```

No new database migration is required in this phase; it uses the existing
`processing_jobs` table from migration 0001.

## Endpoints
- `POST /api/v1/processing/jobs` — authenticated job submission (202)
- `GET /api/v1/processing/jobs` — list current user's jobs
- `GET /api/v1/processing/jobs/{job_id}` — retrieve one owned job

Example request:
```json
{
  "feature": "ai_detector",
  "document_id": "YOUR-OWNED-DOCUMENT-UUID",
  "input_text": "Text to analyze"
}
```

All endpoints require a Bearer access token and the document must belong
to the authenticated user. Jobs are persisted in PostgreSQL and queued in
Redis. Queue failure is reported honestly and recorded as failed.

## Worker
Start a separate PowerShell window from the backend directory:
```powershell
.\.venv\Scripts\Activate.ps1
python -m app.workers.processing_worker
```

IMPORTANT: The worker currently marks dequeued jobs as failed with an explicit
"model gateway not configured" reason. This is intentional: no AI inference
model has been deployed or connected yet, and the system must never fabricate
detector scores or rewritten text. The next implementation milestone is a
self-hosted model gateway plus evaluated model adapters.

This phase does not claim that AI inference is implemented or production-ready.
