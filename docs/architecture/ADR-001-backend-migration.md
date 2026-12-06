# Architecture Decision Record 001 — Backend migration and runtime boundaries

- Status: **Migration in progress; target architecture selected, not yet production-validated**
- Date: 2026-12-06

## Context

The repository contains two backend implementations. The legacy FastAPI/SQLAlchemy service lives under `backend/app/` and has Alembic migrations. A Django/DRF implementation lives under `backend/config/`, `accounts/`, `documents/`, `processing/` and `services/`. The frontend and several README files have previously described different backends, creating a risk of running the wrong server or applying the wrong migration system.

The product's current deployment decision is hosted Claude API inference, PostgreSQL persistence, Redis/Celery background processing and AWS hosting after validation. There is no requirement for self-hosted model inference, GPU rental or vector search at this stage.

## Decision

1. Django + Django REST Framework is the target backend for the ongoing migration.
2. FastAPI/SQLAlchemy/Alembic is retained as a read-only compatibility reference until route parity, data compatibility, authentication and processing behavior are verified. It must not be run concurrently against the same database as an unverified Django schema.
3. PostgreSQL is the system of record. Existing data and Docker volumes must be preserved.
4. Redis + Celery handle asynchronous processing.
5. Anthropic Claude API is the only planned inference provider for the three agreed workflows.
6. Qdrant remains optional and unused until a concrete retrieval feature is designed and tested.
7. The Next.js frontend must call only the selected Django API base URL once migration verification is complete.

## Consequences and required gates

- The Django implementation must pass schema comparison against the Alembic-created database before any migration is applied.
- Existing account/session/document/job rows must be readable and ownership checks must pass.
- Every frontend API call must be checked against Django route and response contracts.
- FastAPI-only tests must be migrated or explicitly isolated; they must not be silently counted as Django tests.
- The legacy FastAPI package can be removed only after parity tests, a backup and explicit release sign-off.
- CI must test Django checks and frontend lint/build. Database-backed integration tests are a separate required gate before release.

## Not decided here

- Pro subscription price and payment provider.
- A calibrated AI-authorship detector. Claude-based pattern assessment is explicitly heuristic and cannot claim >95% authorship accuracy.
- OCR for scanned PDFs.
- A production Qdrant use case.
