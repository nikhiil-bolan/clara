# CLARA Django Backend (FastAPI replacement)

This package is a Django + Django REST Framework port of the FastAPI backend found in the supplied `clara-source.zip`. It retains the existing API route shapes and PostgreSQL table names for users, auth_sessions, documents, document_versions, and processing_jobs. AI workflows continue to use the existing Claude adapter and feature prompts. Redis-backed background processing is implemented with Celery.

## Important compatibility notes

- This is a framework migration, not a claim that production parity has already been proven. Run the checks below and the integration test plan before retiring FastAPI.
- PostgreSQL data is not copied or reset by this package. The Django models use the existing table names. On a database where the three Alembic migrations have already created all five tables, use `migrate --fake-initial` to register the equivalent Django initial migrations without recreating tables.
- Do not run `flush`, drop tables, delete Docker volumes, or run normal initial migrations against a database whose existing tables have not been inspected.
- The existing FastAPI routes do not all use trailing slashes. This port preserves the collection URLs without trailing slashes: `/api/v1/documents` and `/api/v1/processing/jobs`.
- JWT access tokens and hashed, rotating refresh tokens are preserved. Password hashes continue to use `pwdlib[argon2]`.
- Qdrant is only health-checked in this source version; no vector collections or retrieval feature existed in the FastAPI source to port.

## Environment

Use the project-root `.env` (one directory above this backend folder). Required values for local development:

```env
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=postgresql://clara_app:YOUR_DB_PASSWORD@localhost:5432/clara
REDIS_URL=redis://localhost:6379/0
QDRANT_URL=http://localhost:6333
CLAUDE_API_KEY=your-claude-api-key
CLAUDE_MODEL=your-enabled-claude-model-id
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

Do not commit `.env` or expose API keys to the frontend.

## Install and run (PowerShell)

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\backend"
python -m venv .venv-django
.\.venv-django\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If execution policy blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that PowerShell window, then activate again.

### Existing database (Alembic 0001–0003 already applied)

First verify the existing tables in PostgreSQL. If and only if all five tables exist (`users`, `auth_sessions`, `documents`, `document_versions`, `processing_jobs`), run:

```powershell
python manage.py migrate --fake-initial
```

This records Django's initial migrations as applied; it does not alter the existing tables. Inspect `python manage.py showmigrations` afterwards.

### Empty/new database only

For a brand-new empty database, run:

```powershell
python manage.py migrate
```

Do not use this empty-database instruction on the existing CLARA database unless table state has been verified.

### Start Django API

```powershell
python manage.py check
python manage.py runserver 127.0.0.1:8000
```

### Start Celery worker (separate PowerShell window)

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\backend"
.\.venv-django\Scripts\Activate.ps1
celery -A config worker --loglevel=INFO --pool=solo
```

Windows uses Celery's `solo` pool for local development. Use a supported process pool on Linux in deployment.

## API compatibility map

| Existing route | Django route | Purpose |
|---|---|---|
| `GET /` | same | API root |
| `GET /health` | same | Liveness |
| `POST /api/v1/auth/register` | same | Register and issue tokens |
| `POST /api/v1/auth/login` | same | Login |
| `GET /api/v1/auth/me` | same | Current user |
| `POST /api/v1/auth/refresh` | same | Rotate refresh token |
| `POST /api/v1/auth/logout` | same | Revoke refresh token |
| `GET/POST /api/v1/documents` | same | List/create documents |
| `GET/PATCH/DELETE /api/v1/documents/{id}` | same | Read/update/delete document |
| `GET /api/v1/documents/{id}/versions` | same | Version history |
| `GET /api/v1/documents/{id}/versions/{number}` | same | Read version |
| `GET/POST /api/v1/processing/jobs` | same | List/create AI jobs |
| `GET /api/v1/processing/jobs/{id}` | same | Job status/result |
| `GET /api/v1/models/status` | same | Claude configuration status |
| `GET /api/v1/system/info` | same | System information |
| `GET /api/v1/system/health` | same | PostgreSQL/Redis/Qdrant health |

## Validation checklist before switching off FastAPI

1. `python manage.py check`
2. `python manage.py showmigrations`
3. Confirm Django can read existing user/document/job rows.
4. Test register, login, `/me`, refresh rotation and logout.
5. Test document create/list/read/update/delete and version history.
6. Test processing job submission, Celery consumption, job polling, Claude errors and successful outputs.
7. Test ownership isolation with two separate users.
8. Test CORS from the Next.js frontend.
9. Run automated API tests and a production build/deployment test.

The API should not be called production-ready until these pass against the real local PostgreSQL, Redis, Qdrant and Claude configuration.
