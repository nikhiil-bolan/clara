# Generation model service (RunPod GPU)

This serves the same self-hosted generation model for CLARA Humanizer and Human Language Rewrite. Candidate default: `Qwen/Qwen3-14B`; treat it as a candidate, not a production approval. Verify the exact Hugging Face model card, license, usage terms, current vLLM compatibility, VRAM fit, and output quality before paid deployment.

## Run command on a GPU pod

Use a GPU-enabled RunPod Secure Cloud pod with a vLLM-compatible container. Mount persistent model cache/storage if needed. Set these environment variables in the provider's secret/environment settings (never commit them):

- `MODEL_ID=Qwen/Qwen3-14B` (candidate; replace if evaluation selects another model)
- `SERVED_MODEL_NAME=clara-generation`
- `MAX_MODEL_LEN=8192`
- `VLLM_API_KEY` = long random secret

Run `bash start-vllm.sh`. Expose port 8000 only through a private/authenticated RunPod endpoint. Do not make an unauthenticated public port.

CLARA backend setting must be the full OpenAI-compatible base URL **including `/v1`**, e.g. `MODEL_BASE_URL=https://YOUR_PRIVATE_ENDPOINT/v1`; `MODEL_NAME=clara-generation`; `MODEL_API_KEY` must equal `VLLM_API_KEY`.

A40 48 GB is only a candidate. Start with a short on-demand test, inspect GPU memory and latency, and stop the pod immediately after tests. The Dockerfile intentionally uses a placeholder `latest` tag for exploration only; pin an exact tested vLLM release before production.
