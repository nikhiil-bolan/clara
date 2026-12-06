# CLARA Stage 2 — Bulk processing integration

This update connects the Stage 1 bulk workspace to Django + Celery.

## Included

- Authenticated multipart endpoint: `POST /api/v1/bulk/jobs`
- Owner-scoped batch status: `GET /api/v1/bulk/jobs/<batch_id>`
- Selective humanization: `POST /api/v1/bulk/jobs/<batch_id>/humanize`
- Results ZIP: `GET /api/v1/bulk/jobs/<batch_id>/download`
- Additive `BulkBatch` and `BulkFile` database tables; existing users/documents/processing tables are not replaced.
- TXT, MD, DOCX, selectable-text PDF and RTF extraction; ZIP archive ingestion.
- Per-file Celery jobs, status, error reporting and selected-file humanization.
- Frontend upload, polling, result preview, selection and ZIP download.

## Apply to the existing Windows project

1. Stop the Django server and Celery worker with `CTRL+C` before replacing files.
2. Extract this ZIP into the project root:
   `C:\Users\DELL\OneDrive\Documents\clara`
   Allow files under `frontend` and `backend` to be replaced. Do not delete `.env`, `.env.local`, `.venv`, Docker volumes or database files.
3. PowerShell window for backend dependencies and migration:

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\backend"
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
```

`migrate` should apply only the new `processing.0002_bulk_processing` migration because the earlier initial migrations were already registered in the user's local database. Review the output; do not use `--fake`, `flush`, or drop any tables.

4. Start the API in one PowerShell window:

```powershell
python manage.py runserver 127.0.0.1:8000
```

5. Start the Celery worker in a second backend PowerShell window:

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\backend"
.\.venv\Scripts\Activate.ps1
celery -A config worker --loglevel=INFO --pool=solo
```

6. Start the frontend in another PowerShell window:

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\frontend"
npm run dev
```

Open `http://localhost:3000` and sign in.

## Limits currently enforced

- 100 extracted files per batch
- 25 MB per extracted file
- 200 MB combined extracted payload
- PDF up to 100 pages
- Extracted text up to 200,000 characters per file
- Supported text-bearing formats: TXT, MD, DOCX, PDF, RTF
- ZIP archives are expanded server-side; encrypted entries and symlinks are rejected

These are initial product limits, not plan entitlements. Browser folder selection and ZIP are supported; nested paths are retained in batch metadata and result ZIP paths.

## Important limitations / release gates

- Scanned PDFs need OCR; they currently fail with an explicit message.
- DOCX extraction reads paragraphs and tables, but generated humanized output is plain TXT. Original DOCX formatting is not reconstructed yet.
- Detection uses the current Claude-based heuristic assessment. It is not an authorship proof or independently validated detector.
- Uploaded source files are stored under Django `MEDIA_ROOT` on local disk. This is suitable for local development only; production requires private S3 storage, malware scanning, retention/deletion controls, and operational monitoring.
- No automated end-to-end tests were run in this build environment. Python files passed `compileall`; frontend build/typecheck could not be completed because React/Next dependencies were not installed in this isolated build environment.
- The Windows Celery worker must be running for files to progress beyond queued. Use `--pool=solo` for local Windows development.
- If the Claude API key/model is not configured or rate limits are reached, individual files will show failed status and an error. No detector accuracy promise is made.

## API payloads

`POST /api/v1/bulk/jobs` is `multipart/form-data`:
- `action`: `detect`, `humanize`, or `both`
- `files`: repeated file fields
- `relative_paths`: JSON array matching the uploaded files, used to preserve folder paths

`POST /api/v1/bulk/jobs/<id>/humanize` JSON:

```json
{"file_ids": ["uuid", "uuid"]}
```

For `both`, the initial run detects each file. Users then select completed files and explicitly request humanization.
