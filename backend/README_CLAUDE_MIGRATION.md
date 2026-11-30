# CLARA Claude API migration patch

This patch converts all three existing CLARA processing features to one hosted
Anthropic Claude Messages API integration. It does not add new product features.

## Included changes
- Fixes the SQLAlchemy login crash by adding `User.auth_sessions`, matching
  `AuthSession.user`'s existing `back_populates`.
- Replaces the self-hosted generation + separate classifier gateway with a
  single Claude API adapter.
- Routes AI Detector, AI Remover, and Rewrite in Human Language through Claude.
- Keeps detector results explicitly heuristic/uncertain, not proof of authorship.
- Keeps Redis/PostgreSQL job queue, authentication, documents and versions.
- No GPU, RunPod, vLLM, separate classifier, or OpenAI API is required.

## Apply safely (PowerShell)

From the project root:
```powershell
cd C:\Users\DELL\OneDrive\Documents\clara
Copy-Item backend backend_backup_before_claude -Recurse
```
Extract this ZIP into a temporary folder. Copy the ZIP's `backend` folder into
your existing project root and merge/replace matching files. Do not replace
`.env`, Docker volumes, the frontend, or the database.

Install the SDK in the existing virtual environment:
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-claude.txt
```

Add these variables to the project-root `.env` (keep your existing DB/JWT values):
```dotenv
CLAUDE_API_KEY=your_key_here
CLAUDE_MODEL=your_current_anthropic_model_id
CLAUDE_TIMEOUT_SECONDS=180
CLAUDE_MAX_TOKENS=8192
```
Do not send the API key in chat, put it in frontend variables, or commit `.env`.
Use a currently enabled model ID from your Anthropic Console; the code reads it
from the environment so the model can be changed without code edits.

Restart backend and worker from `backend`:
```powershell
uvicorn app.main:app --reload
```
In a second terminal:
```powershell
cd C:\Users\DELL\OneDrive\Documents\clara\backend
.\.venv\Scripts\Activate.ps1
python -m app.workers.processing_worker
```

## Database safety
No migration is needed for the `auth_sessions` relationship fix. The database
table already exists in migration `0002_auth_sessions`; this patch only repairs
the ORM relationship mapping. Do not drop or recreate the database.

## Important detector limitation
A general-purpose LLM is not a validated authorship detector. CLARA's detector
returns a cautious style-based heuristic and must display its uncertainty.
Do not market its scores as calibrated probabilities, proof, or guaranteed
accuracy. A proper detector requires a separately evaluated detector model and
representative benchmark data; this project intentionally does not pretend
Claude alone can provide that.

## Current verification status
The source review establishes the code-level defect and this patch's intended
changes. It has not yet been run against your local Windows environment or
Anthropic account. After applying, test login and then run one sample per feature.
