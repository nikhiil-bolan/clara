# CLARA Unified Workspace — Stage 1

This update replaces the three separate tool cards with one unified AI workspace.

## Included
- Existing login, registration, token handling, document library and Django API integration retained.
- Single-document AI detection using the existing `ai_detector` processing feature.
- Optional humanization action after a completed detection, using the existing `ai_remover` feature.
- Direct humanization is also available as a secondary action beside the detection action.
- New bulk-processing mode with local file/folder selection, accepted-extension checks and proposed batch limits.

## Important status
- Single-document API calls use the existing document and processing endpoints.
- Bulk mode currently performs browser-side file selection and validation only. It deliberately does not upload files or claim to process them. A dedicated Django upload/bulk-job API, secure storage, extraction pipeline, Celery orchestration and ZIP export are required in Stage 2.
- Proposed initial limits in this UI: 100 files, 25 MB per file, 200 MB per batch. These must also be enforced server-side before release.
- Accepted extensions shown: TXT, DOCX, PDF, RTF, MD and ZIP. Extraction/OCR and formatting-preserving conversion are not implemented by this frontend change.
- Detection output must be treated as uncertain indicators, not proof of authorship.

## Install
Extract the contents of this archive into the existing project `frontend` directory, replacing matching source files. Keep the existing `.env.local` file; this archive does not contain it.

From PowerShell:

```powershell
cd "C:\Users\DELL\OneDrive\Documents\clara\frontend"
npm ci
npm run dev
```

Run a production build before release:

```powershell
npm run build
```

If the existing frontend folder has a different `package-lock.json` or dependency state, preserve its `.env.local` and run `npm ci` from this folder.
