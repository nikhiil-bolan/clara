#!/usr/bin/env bash
set -euo pipefail
: "${MODEL_ID:=Qwen/Qwen3-14B}"
: "${SERVED_MODEL_NAME:=clara-generation}"
: "${MAX_MODEL_LEN:=8192}"
: "${VLLM_API_KEY:?Set VLLM_API_KEY to a long random secret}"
exec vllm serve "$MODEL_ID" \
  --served-model-name "$SERVED_MODEL_NAME" \
  --host 0.0.0.0 --port 8000 \
  --api-key "$VLLM_API_KEY" \
  --max-model-len "$MAX_MODEL_LEN" \
  --dtype auto
