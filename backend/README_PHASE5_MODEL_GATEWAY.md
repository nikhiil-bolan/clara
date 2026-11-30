# CLARA Phase 5 — Self-hosted Model Gateway

This cumulative package contains Phases 1–5. It adds an adapter layer; it does **not** deploy a model, provision a GPU, or claim that inference is live.

## What this phase adds
- OpenAI-compatible HTTP adapter for a self-hosted vLLM generation server (`/v1/models` and `/v1/chat/completions`).
- Separate detector adapter (`GET /health`, `POST /predict` with `{"text":"..."}`), because a detector classifier is not the same thing as a generative LLM.
- `GET /api/v1/models/status` to report configuration and endpoint reachability without exposing credentials.
- Explicit not-configured/unavailable errors; no fake outputs and no hosted Claude/OpenAI inference.

## Install into the existing project
1. Stop the backend with `Ctrl+C`.
2. Back up your existing project folder.
3. Extract this ZIP to a temporary folder.
4. Copy the contents of its `backend` folder into your existing `swiftwriter\backend` folder, allowing the new files to merge/overwrite. Do not replace the project-root `.env`, frontend, or `docker-compose.yml`.
5. In the active backend virtual environment, run:

```powershell
pip install -r requirements.txt
uvicorn app.main:app --reload
```

No database migration is required in Phase 5.

## Verify
Open `http://127.0.0.1:8000/docs`, find **Model Gateway**, and call `GET /api/v1/models/status`.
With no model endpoint configured, both services should report `not_configured`. This is expected and honest.

## Configure later, after model deployment
Add these variables to the existing project-root `.env` (do not share secret values in chat):

```dotenv
MODEL_BASE_URL=http://YOUR_VLLM_HOST:8000/v1
MODEL_API_KEY=
MODEL_NAME=YOUR_SERVED_MODEL_NAME
DETECTOR_BASE_URL=http://YOUR_DETECTOR_HOST:8001
MODEL_TIMEOUT_SECONDS=90
```

For a vLLM server, `MODEL_BASE_URL` should include `/v1`; the adapter appends `/models` and `/chat/completions`. The detector service must implement the separate `/health` and `/predict` contract described above. Do not set dummy URLs. Do not expose model endpoints publicly without authentication/network controls.

## Important boundaries
- This phase provides integration plumbing, not model weights, model deployment, quality validation, or production security certification.
- The processing worker remains deliberately non-generative until its feature-specific execution pipeline is implemented and connected to validated models.
- Detector scores are probabilistic signals, not proof of authorship. Do not claim universal accuracy.
- Humanizer/rewrite outputs must preserve meaning, factual claims, names, numbers, dates, units, and citations; evaluate this before launch.
- Check model license and commercial-use terms before deployment.
- Do not provision paid GPU compute until model selection, endpoint deployment, and budget approval.
