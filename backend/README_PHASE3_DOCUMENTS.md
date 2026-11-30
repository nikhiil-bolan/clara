# CLARA Phase 3 — Document Management

This package is a cumulative backend update: it includes the Phase 1 foundation
and Phase 2 authentication code, plus Phase 3 document management. Merge its
`backend` directory into the existing project backend; do not replace the
project root, frontend, Docker volumes, or `.env`.

## Features added
- Authenticated document create, list, retrieve, update and delete endpoints.
- Every query is scoped to the authenticated owner; cross-account access returns 404.
- Search by title or current text, with bounded pagination.
- Immutable snapshots on creation and each update.
- Version-history listing and retrieval.
- PostgreSQL migration `0003_document_versions`.
- Request validation and a 200,000-character per-document content limit.

## Install on Windows PowerShell
From the project root, first stop Uvicorn with Ctrl+C. Back up the backend:
```powershell
Copy-Item backend backend_backup_phase3 -Recurse
```
Extract the ZIP and copy the contents of its `backend` folder into the existing
project `backend` folder, replacing matching files. Keep the root `.env`.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs.

## Endpoints
- `POST /api/v1/documents`
- `GET /api/v1/documents?q=&limit=20&offset=0`
- `GET /api/v1/documents/{document_id}`
- `PATCH /api/v1/documents/{document_id}`
- `DELETE /api/v1/documents/{document_id}`
- `GET /api/v1/documents/{document_id}/versions`
- `GET /api/v1/documents/{document_id}/versions/{version_number}`

All endpoints require `Authorization: Bearer <access_token>`.
Obtain a token through the existing `/api/v1/auth/login` endpoint. In Swagger,
click **Authorize**, enter `Bearer <access_token>` if the dialog does not add
the Bearer prefix automatically, and authorize.

## Example create request
```json
{
  "title": "My first CLARA document",
  "content": "This is the first saved draft."
}
```

## Example update request
```json
{
  "title": "Revised title",
  "content": "This is the revised document content."
}
```

## Important boundaries
This phase does not implement file uploads, S3/object storage, collaborative
editing, autosave, restore/rollback UI, full-text indexing, or AI inference.
Version history is append-only through this API, but a restore endpoint is
intentionally deferred. The package has not been run against the user's local
database; apply the migration and run the tests locally before treating it as
verified.
