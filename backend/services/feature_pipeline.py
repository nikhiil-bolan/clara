"""Feature-specific orchestration for CLARA's three Claude-powered workflows."""
from typing import Any
from services.quality_checks import protected_detail_warnings

from services.model_gateway import (
    ModelGatewayError, detect_text, evaluate_preservation, generate_text,
)

MAX_OUTPUT_MULTIPLIER = 4

HUMANIZER_PROMPT = """You are CLARA's clarity and naturalness editor. Improve the supplied
text's natural flow, clarity, rhythm and readability while preserving the author's
meaning and intent. Preserve all factual claims, names, numbers, dates, units,
citations, quotations, code, and technical terms. Do not add facts, sources, or
claims. Do not promise or optimize for bypassing AI detectors. Do not imitate a
specific living person's style. Return only the revised text."""

VOCABULARY_PROMPT = """You are CLARA's vocabulary enhancement editor. Improve precision, variety and appropriateness of word choice while preserving the author's voice, meaning, tone, factual claims and level of formality. Prefer clear, context-appropriate vocabulary over obscure or inflated words. Do not change names, numbers, dates, units, citations, quotations, code or technical terms. Do not add facts or alter sentence meaning. Return only the revised text."""

REWRITE_PROMPT = """You are CLARA's plain-language rewriting assistant. Rewrite the
supplied text in clear, natural, human-readable language at a similar level of
detail unless clarity requires otherwise. Preserve the original meaning, factual
claims, names, numbers, dates, units, citations, quotations, code, and technical
terms. Do not invent information or references. Return only the rewritten text."""


def _validate_text_output(source: str, output: str) -> str:
    if not isinstance(output, str) or not output.strip():
        raise ModelGatewayError("Claude returned an empty result.")
    if len(output) > max(1000, len(source) * MAX_OUTPUT_MULTIPLIER):
        raise ModelGatewayError("Generated output exceeded the permitted size limit.")
    return output.strip()


async def run_feature(feature: str, text: str) -> tuple[str | None, dict[str, Any]]:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Input text cannot be empty.")

    if feature == "ai_detector":
        raw = await detect_text(text)
        label = raw["label"]
        ai = float(raw["ai_probability"])
        human = float(raw["human_probability"])
        confidence = raw.get("confidence", "low")
        if abs(ai - human) < 0.20 or confidence == "low":
            label = "uncertain"
            confidence = "low"
        metadata = {
            "label": label,
            "ai_probability": ai,
            "human_probability": human,
            "model_version": raw["model_version"],
            "confidence": confidence,
            "score_type": "uncalibrated_heuristic_estimate",
            "uncertainty_notice": "Scores are not calibrated probabilities and cannot establish authorship.",
            "interpretation": (
                "Heuristic language-pattern assessment only. Claude cannot verify "
                "authorship; this result is not proof and may be wrong."
            ),
            "explanation": str(raw.get("explanation", ""))[:2000],
            "provider": "anthropic",
        }
        return None, metadata

    if feature == "ai_remover":
        output = await generate_text(system_prompt=HUMANIZER_PROMPT, user_text=text, temperature=0.25)
    elif feature == "vocabulary_enhance":
        output = await generate_text(system_prompt=VOCABULARY_PROMPT, user_text=text, temperature=0.15)
    elif feature == "human_language_rewrite":
        output = await generate_text(system_prompt=REWRITE_PROMPT, user_text=text, temperature=0.15)
    else:
        raise ValueError(f"Unsupported CLARA feature: {feature}")

    clean = _validate_text_output(text, output)
    try:
        preservation = await evaluate_preservation(text, clean)
    except Exception as exc:
        preservation = {"meaning_status": "uncertain", "factual_status": "uncertain", "review_required": True, "changed_facts": [], "notes": "Automated preservation review was unavailable. Compare the revised text with the original.", "method": "review_unavailable", "is_calibrated": False}
    deterministic_warnings = protected_detail_warnings(text, clean)
    if deterministic_warnings:
        preservation["review_required"] = True
        if preservation.get("meaning_status") == "preserved":
            preservation["meaning_status"] = "possible_change"
        if preservation.get("factual_status") == "consistent":
            preservation["factual_status"] = "possible_change"
    preservation["deterministic_warnings"] = deterministic_warnings
    return clean, {
        "feature": feature,
        "provider": "anthropic",
        "model": "configured_claude_model",
        "meaning_preservation_requested": True,
        "preservation_review": preservation,
        "disclaimer": "Review the result before relying on it; automated rewriting can alter nuance.",
    }
