"""Minimal self-hosted transformer classifier API for a separately trained detector.

Requires a real, evaluated sequence-classification model artifact. It deliberately
refuses to start if no model path is mounted; no demo predictions are returned.
"""
import os
from typing import Any
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification

MODEL_PATH = os.getenv("DETECTOR_MODEL_PATH", "/models/detector")
MODEL_VERSION = os.getenv("DETECTOR_MODEL_VERSION", "unset")
API_KEY = os.getenv("DETECTOR_API_KEY", "")
AI_LABEL_ID = int(os.getenv("AI_LABEL_ID", "1"))
HUMAN_LABEL_ID = int(os.getenv("HUMAN_LABEL_ID", "0"))
MAX_CHARS = int(os.getenv("DETECTOR_MAX_CHARS", "200000"))
app = FastAPI(title="CLARA Detector Service", version="1.0.0")
tokenizer = None
model = None

class PredictRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_CHARS)

@app.on_event("startup")
def load_model() -> None:
    global tokenizer, model
    if not os.path.isdir(MODEL_PATH):
        raise RuntimeError(f"Detector model artifact not found at {MODEL_PATH}; refusing to start with fake output.")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_PATH, local_files_only=True)
    model.eval()
    n = int(model.config.num_labels)
    if AI_LABEL_ID == HUMAN_LABEL_ID or min(AI_LABEL_ID, HUMAN_LABEL_ID) < 0 or max(AI_LABEL_ID, HUMAN_LABEL_ID) >= n:
        raise RuntimeError("AI_LABEL_ID/HUMAN_LABEL_ID must be distinct valid classifier output indices.")
    if MODEL_VERSION == "unset":
        raise RuntimeError("Set DETECTOR_MODEL_VERSION to the evaluated model version.")

def authorize(authorization: str | None) -> None:
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Detector API key is not configured.")
    if authorization != f"Bearer {API_KEY}":
        raise HTTPException(status_code=401, detail="Unauthorized")

@app.get("/health")
def health(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    authorize(authorization)
    return {"status": "ok" if model is not None else "not_ready", "model_version": MODEL_VERSION}

@app.post("/predict")
def predict(body: PredictRequest, authorization: str | None = Header(default=None)) -> dict[str, Any]:
    authorize(authorization)
    if model is None or tokenizer is None:
        raise HTTPException(status_code=503, detail="Detector model is not loaded.")
    encoded = tokenizer(body.text, return_tensors="pt", truncation=True, max_length=512)
    with torch.inference_mode():
        logits = model(**encoded).logits[0]
        probs = torch.softmax(logits, dim=-1)
    ai = float(probs[AI_LABEL_ID].item())
    human = float(probs[HUMAN_LABEL_ID].item())
    label = "ai" if ai >= 0.65 else ("human" if human >= 0.65 else "uncertain")
    return {
        "label": label,
        "ai_probability": ai,
        "human_probability": human,
        "model_version": MODEL_VERSION,
        "explanation": "Probabilistic classifier estimate only; not proof of authorship.",
    }
