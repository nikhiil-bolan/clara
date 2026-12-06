# CLARA Frontend — replacement

This folder is intended to replace the existing `frontend/` directory in the CLARA repository. It uses the approved monochrome workspace design and connects to the API routes found in the supplied CLARA backend source.

## Requirements
- Node.js 20.9 or newer
- The existing CLARA API running (default `http://127.0.0.1:8000`)

## Install and run (PowerShell)
```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\frontend"
Copy-Item .env.example .env.local -ErrorAction SilentlyContinue
npm ci
npm run dev
```
Open `http://localhost:3000`.

If the API is hosted elsewhere, set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` and restart Next.js.

## Implemented API connections
- `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`
- `POST /api/v1/documents`, `GET /api/v1/documents`, `GET /api/v1/documents/{id}`, `PATCH /api/v1/documents/{id}`, `DELETE /api/v1/documents/{id}`
- `POST /api/v1/processing/jobs`, `GET /api/v1/processing/jobs/{id}`

The frontend saves source text as a document before creating a processing job, then polls the job endpoint while it is queued or running. The actual AI result depends on the backend worker, configured provider credentials, and the existing processing pipeline. The UI does not fabricate results.

## Notes
- This is a frontend replacement only. It does not migrate or modify the backend.
- Keep the original backend directory unchanged.
- The component showcase is available at `/components` for internal UI review.
