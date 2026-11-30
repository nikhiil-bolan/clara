# Detector classifier service

This service is a serving wrapper, not a pretrained detector. You must provide a separately trained/evaluated Hugging Face sequence-classification artifact at `/models/detector`. Configure `DETECTOR_MODEL_VERSION`, `DETECTOR_API_KEY`, `AI_LABEL_ID`, and `HUMAN_LABEL_ID` to match that artifact. The service fails startup if the model directory/version/label indices are invalid.

Build: `docker build -t clara-detector .`
Run with a read-only model mount and private networking: `docker run --rm -p 8080:8080 -v /secure/path/to/model:/models/detector:ro -e DETECTOR_API_KEY='...' -e DETECTOR_MODEL_VERSION='your-evaluated-version' -e AI_LABEL_ID=1 -e HUMAN_LABEL_ID=0 clara-detector`

Do not expose port 8080 publicly without TLS and network restrictions. Use a separate secret from the generation endpoint. Detector probabilities are estimates, not proof of authorship. Validate label order from the training config before setting indices.
