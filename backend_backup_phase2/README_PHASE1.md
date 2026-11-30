# CLARA backend — Phase 1 integration

This update adds live PostgreSQL, Redis and Qdrant dependency checks, SQLAlchemy models and an Alembic migration for users, documents and processing jobs.

## Run locally (PowerShell)

From the project root (`swiftwriter`):

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The root `.env` file is read from the `backend` working directory. Keep secrets out of source control.

## Verify

Open `http://127.0.0.1:8000/docs` and run:

- `GET /health` — API process liveness only.
- `GET /api/v1/system/health` — live checks against PostgreSQL, Redis and Qdrant. Returns HTTP 503 if any dependency is unavailable.
- `GET /api/v1/system/info` — application configuration summary; inference remains explicitly unconfigured.

You can also run:

```powershell
alembic current
pytest
```

## Notes

- Migration `0001_core_tables` creates `users`, `documents` and `processing_jobs`.
- Password hashes are stored, never plaintext passwords. Authentication endpoints are not part of this phase.
- Qdrant is connected and checked, but no vector collection is created until an embedding model and vector dimensions are selected.
- No AI inference is implemented in this phase.
