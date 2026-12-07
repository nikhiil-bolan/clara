# CLARA

CLARA is a writing-intelligence product with three workflows:
1. **AI Detector** — cautious language-pattern assessment, never proof of authorship.
2. **AI Remover / Humanizer** — revise clarity and natural flow while preserving meaning.
3. **Rewrite in Human Language** — rewrite supplied text in clear, natural language.
4. **Vocabulary Enhancement** — improve precision and word choice while preserving meaning and technical terms.

## Product and infrastructure decisions

- Frontend: Next.js 15, React 19 and TypeScript.
- Target backend: Django + Django REST Framework. The Django implementation is the active migration target; the legacy FastAPI/SQLAlchemy implementation remains in `backend/app/` as a compatibility reference until parity and data-safety checks pass.
- Database: PostgreSQL.
- Background work: Celery with Redis.
- AI inference: hosted Anthropic Claude API only. No self-hosted inference models and no rented GPUs.
- Qdrant: optional dependency only. No vector retrieval feature is currently implemented; it must not be treated as a required runtime service until a real use case is added.
- Deployment target: AWS, after local integration and release checks.
- Secrets belong in the server-side project-root `.env`; never commit keys or expose them through `NEXT_PUBLIC_*` variables.

## Repository status

This repository is under active implementation. The public site, workspace, Django migration, Claude adapter and plan/bulk foundations are present, but this does **not** mean all workflows have passed end-to-end verification. Do not call the application production-ready until the CI checks and the integration/release checklist pass.

The Django migration must preserve the existing PostgreSQL data. Do not drop volumes, reset the database, run `flush`, or fake migrations until the actual schema has been inspected.

## Agreed plan limits

| Account | Per-operation text limit |
|---|---:|
| Guest | 250 words |
| Free signed-in | 700 words |
| Pro | 5,000 words |
| Plus | Higher than Pro; exact limit configurable and not enabled until approved |

Detection and humanization are separate operations. These are per-operation limits, not daily or monthly quotas. Pro bulk processing has a combined maximum of 5,000 extracted words across the batch. Pro pricing is not finalized. Plus is a planned higher tier; its per-operation and bulk limits must be explicitly approved before it can be enabled. The backend defaults Plus limits to zero (disabled), and checkout refuses Plus until both limits exceed Pro and a Plus Paddle price is configured. Over-limit inputs must be rejected clearly, never silently truncated.

## Repository layout

- `frontend/` — Next.js application.
- `backend/config/`, `accounts/`, `documents/`, `processing/`, `services/` — Django target backend.
- `backend/app/` and `backend/alembic/` — legacy FastAPI/SQLAlchemy source retained during migration verification.
- `docker-compose.yml` — local PostgreSQL, Redis and optional Qdrant services.
- `.github/workflows/ci.yml` — automated repository checks.

## Local setup

1. Install Node.js 20.9+ and Python 3.11+.
2. Copy `.env.example` to `.env` and replace every local placeholder with secure values.
3. Install frontend dependencies with `npm ci` from `frontend/`.
4. Install backend dependencies with `python -m pip install -r requirements.txt` from `backend/`.
5. Start PostgreSQL and Redis with Docker Compose. Qdrant is optional for the current feature set.
6. Inspect the current database schema and migration state before applying Django migrations.
7. Run backend checks, frontend lint/build, then the integration tests documented in `docs/RELEASE_CHECKLIST.md`.

Detailed Windows commands will be provided once the repository implementation and dependency manifests are finalized.

## Security

Never commit `.env`, Anthropic keys, database passwords, refresh tokens, private certificates or production credentials. Rotate any credential that has ever been committed or shared. Production deployment must use a secret manager, HTTPS, secure cookies/token handling, restrictive CORS and explicit upload limits.

## Billing integration

CLARA includes a provider-backed subscription foundation and Paddle checkout/portal/webhook endpoints. Start in Paddle sandbox. Configure `PADDLE_API_KEY`, `PADDLE_WEBHOOK_SECRET`, `PADDLE_PRICE_PRO_MONTHLY`, and optionally `PADDLE_PRICE_PRO_ANNUAL`. For Plus, only after approving higher limits, configure `CLARA_PLUS_WORD_LIMIT`, `CLARA_PLUS_BULK_WORD_LIMIT`, `PADDLE_PRICE_PLUS_MONTHLY`, and/or `PADDLE_PRICE_PLUS_ANNUAL` in the server-side project-root `.env`. Configure the Paddle webhook destination as `/api/v1/auth/billing/paddle/webhook` and subscribe to `subscription.created`, `subscription.updated`, and relevant cancellation/status events. Do not enable live checkout until Paddle approves the merchant account, product prices, checkout domain and webhook endpoint. The application does not invent prices; Paddle displays the configured price during hosted checkout.
