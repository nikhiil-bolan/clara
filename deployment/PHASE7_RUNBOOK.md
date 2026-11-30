# Phase 7 runbook — do these in order

1. Apply the two-file backend patch locally (instructions in package README). This does not incur cloud cost.
2. Verify the Model Gateway status endpoint still responds and both models are `not_configured`.
3. Approve the generation model only after checking the exact model card/license and a small representative CLARA evaluation set. Qwen3-14B is a candidate, not a locked decision.
4. Check current RunPod Secure Cloud A40 availability and full quote (GPU, volume, network/egress, taxes). Start a short on-demand instance only after the user approves the displayed cost.
5. Deploy generation endpoint with authentication and private access; set `MODEL_BASE_URL` ending in `/v1`, `MODEL_NAME`, and `MODEL_API_KEY`.
6. Select or train a detector classifier; verify its dataset rights, domain coverage, label mapping, calibration, false-positive rate and cross-model generalization. No detector weights are included in this package.
7. Deploy detector privately; set `DETECTOR_BASE_URL` and a distinct `DETECTOR_API_KEY`.
8. Run integration and benchmark tests; stop GPU when not in use.
9. Only call Phase 7 complete after all acceptance criteria in README pass.
