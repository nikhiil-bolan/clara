# Archived separate detector-service experiment — not used by current CLARA

This folder contains an experimental standalone classifier wrapper. It is not a pretrained model and does not contain validated detector weights. It is **not part of the approved current production deployment path**.

The current CLARA release uses its backend feature pipeline and hosted Claude API integration. Do not provision a separate GPU/model-serving detector endpoint as part of the current architecture.

Detector quality still requires a representative, independently labeled evaluation dataset, calibration, false-positive/false-negative analysis and documented acceptance before making accuracy claims.
