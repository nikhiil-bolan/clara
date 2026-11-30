# CLARA Phase 6 — Feature-specific AI pipelines

This cumulative package includes Phases 1–5 plus Phase 6. It adds orchestration for exactly three CLARA features:

- `ai_detector`: calls the separately hosted classifier service.
- `ai_remover`: calls the self-hosted generation endpoint for clarity/naturalness editing. It does not promise detector evasion.
- `human_language_rewrite`: calls the self-hosted generation endpoint for plain-language rewriting.

## Install

1. Stop the backend and worker (`Ctrl+C`).
2. Extract this ZIP.
3. Copy the contents of its `backend` folder into your existing `C:\Users\DELL\OneDrive\Documents\swiftwriter\backend` folder, merging folders and replacing files when prompted.
4. Do not replace the project-root `.env` file. Do not share its secrets.
5. Activate the existing virtual environment and install requirements:

```powershell
cd C:\Users\DELL\OneDrive\Documents\swiftwriter\backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Run the worker in a second PowerShell window

```powershell
cd C:\Users\DELL\OneDrive\Documents\swiftwriter\backend
.\.venv\Scripts\Activate.ps1
python -m app.workers.processing_worker
```

Keep both processes running while testing.

## Required model response contracts

### Generation endpoint
The configured vLLM-compatible endpoint must support `GET /v1/models` and `POST /v1/chat/completions`. The existing gateway base URL is expected to include `/v1` (for example `http://host:8000/v1`). The response must follow the OpenAI chat-completions response shape.

### Detector endpoint
- `GET /health` returns a successful HTTP status when ready.
- `POST /predict` accepts `{"text":"..."}`.
- Response JSON must include `label` (`ai`, `human`, `mixed`, or `uncertain`), `ai_probability` (0–1), `human_probability` (0–1), and non-empty `model_version`. Optional `explanation` is accepted.

## Environment variables
Add these to the existing root `.env` only after the model services have actually been deployed:

```dotenv
MODEL_BASE_URL=http://YOUR_GENERATION_HOST:8000/v1
MODEL_NAME=YOUR_SERVED_MODEL_NAME
MODEL_API_KEY=
DETECTOR_BASE_URL=http://YOUR_DETECTOR_HOST:8001
MODEL_TIMEOUT_SECONDS=90
```

Do not use the example host strings as real endpoints. Do not add OpenAI or Claude hosted API keys; these pipelines are designed for self-hosted endpoints.

## Verify

- Open `http://127.0.0.1:8000/docs`.
- Create a document first, then submit a job under **AI Processing** using its document ID and one of the three exact feature keys.
- Query the job by ID until it reaches `completed` or `failed`.
- A missing model endpoint should produce a failed job with an honest error, never mock output.

For detector jobs, `output_text` remains null and the probabilities/label are stored in `result_metadata`. The score is probabilistic and is not proof of authorship. Always review generated text because rewriting can change nuance.

## Important implementation boundary

This phase implements the backend orchestration and response validation. It does **not** deploy model weights, provision RunPod, provide a trained detector, benchmark quality, implement billing/quotas, or make the product production-ready by itself. Do not start paid GPU instances until model licensing, deployment, endpoint security and benchmark plans are confirmed.
