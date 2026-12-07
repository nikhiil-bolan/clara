"""Anthropic Claude API adapter for every CLARA AI feature.

The API key is read only from the server environment. It is never returned
from status endpoints or sent to the browser.
"""
from typing import Any
import json

from anthropic import AsyncAnthropic, APIError, APITimeoutError

from django.conf import settings


class ModelNotConfigured(RuntimeError):
    pass


class ModelGatewayError(RuntimeError):
    pass


def model_configuration() -> dict[str, Any]:
    return {
        "provider": "anthropic",
        "provider_type": "hosted_claude_api",
        "configured": bool(settings.CLAUDE_API_KEY and settings.CLAUDE_MODEL),
        "model": settings.CLAUDE_MODEL if settings.CLAUDE_API_KEY and settings.CLAUDE_MODEL else None,
        "features": ["ai_detector", "ai_remover", "human_language_rewrite", "vocabulary_enhance"],
        "api_key_present": bool(settings.CLAUDE_API_KEY),
    }


async def generation_health() -> dict[str, Any]:
    if not settings.CLAUDE_API_KEY or not settings.CLAUDE_MODEL:
        return {"status": "not_configured"}
    return {"status": "configured", "provider": "anthropic", "model": settings.CLAUDE_MODEL}


async def detector_health() -> dict[str, Any]:
    # Detector is not a separate classifier service: it uses Claude with a
    # dedicated analysis prompt and conservative uncertainty handling.
    if not settings.CLAUDE_API_KEY or not settings.CLAUDE_MODEL:
        return {"status": "not_configured"}
    return {"status": "configured", "provider": "anthropic", "model": settings.CLAUDE_MODEL}


async def claude_message(*, system_prompt: str, user_text: str, temperature: float = 0.2,
                         max_tokens: int | None = None) -> str:
    if not settings.CLAUDE_API_KEY or not settings.CLAUDE_MODEL:
        raise ModelNotConfigured(
            "Claude API is not configured. Set CLAUDE_API_KEY and CLAUDE_MODEL in the project-root .env."
        )
    if not user_text.strip():
        raise ValueError("Input text cannot be empty.")

    client = AsyncAnthropic(
        api_key=settings.CLAUDE_API_KEY,
        timeout=settings.CLAUDE_TIMEOUT_SECONDS,
        max_retries=2,
    )
    try:
        response = await client.messages.create(
            model=settings.CLAUDE_MODEL,
            max_tokens=max_tokens or settings.CLAUDE_MAX_TOKENS,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_text}],
        )
        chunks = [
            block.text for block in response.content
            if getattr(block, "type", None) == "text" and isinstance(getattr(block, "text", None), str)
        ]
        result = "\n".join(chunks).strip()
        if not result:
            raise ModelGatewayError("Claude returned an empty response.")
        return result
    except (ModelNotConfigured, ModelGatewayError):
        raise
    except APITimeoutError as exc:
        raise ModelGatewayError("Claude API request timed out. Please retry.") from exc
    except APIError as exc:
        # Avoid leaking request headers, keys, or raw provider payloads.
        status = getattr(exc, "status_code", None)
        if status in (401, 403):
            raise ModelGatewayError("Claude API authentication or permission failed. Check server configuration.") from exc
        if status == 429:
            raise ModelGatewayError("Claude API rate limit or quota reached. Please retry later.") from exc
        raise ModelGatewayError(f"Claude API request failed (HTTP {status or 'unknown'}).") from exc
    finally:
        await client.close()


async def generate_text(*, system_prompt: str, user_text: str, temperature: float = 0.25) -> str:
    return await claude_message(
        system_prompt=system_prompt,
        user_text=user_text,
        temperature=temperature,
    )


async def detect_text(text: str) -> dict[str, Any]:
    system_prompt = """You are CLARA's cautious text-style assessment component.
Assess only observable linguistic patterns in the supplied passage. You CANNOT
know who wrote it and MUST NOT present your assessment as proof, forensic
attribution, or a reliable determination of authorship. Short, edited, translated,
formulaic, technical, and non-native writing is especially difficult to assess.
Return exactly one JSON object with:
{
  "label": "ai" | "human" | "mixed" | "uncertain",
  "ai_probability": number from 0 to 1,
  "human_probability": number from 0 to 1,
  "model_version": short model identifier,
  "explanation": short explanation of observable signals and limitations,
  "confidence": "low" | "medium" | "high"
}
Use "uncertain" and low confidence unless the passage contains multiple strong,
independent signals. Probabilities are heuristic impressions, not calibrated
statistical probabilities. Do not infer authorship from topic, grammar quality,
or polished language alone. The two numeric values should sum to 1."""
    raw = await claude_message(
        system_prompt=system_prompt,
        user_text=text,
        temperature=0,
        max_tokens=1200,
    )
    try:
        # Permit fenced JSON but reject malformed or incomplete responses.
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        data = json.loads(cleaned)
    except (ValueError, TypeError) as exc:
        raise ModelGatewayError("Claude detector response was not valid JSON.") from exc

    label = data.get("label")
    confidence = data.get("confidence", "low")
    if confidence not in {"low", "medium", "high"}:
        raise ModelGatewayError("Claude detector returned an invalid confidence level.")
    ai = data.get("ai_probability")
    human = data.get("human_probability")
    if label not in {"ai", "human", "mixed", "uncertain"}:
        raise ModelGatewayError("Claude detector returned an unsupported label.")
    if not isinstance(ai, (int, float)) or isinstance(ai, bool):
        raise ModelGatewayError("Claude detector returned an invalid AI score.")
    if not isinstance(human, (int, float)) or isinstance(human, bool):
        raise ModelGatewayError("Claude detector returned an invalid human score.")
    if not (0 <= ai <= 1 and 0 <= human <= 1):
        raise ModelGatewayError("Claude detector scores must be between 0 and 1.")
    if abs((ai + human) - 1.0) > 0.08:
        raise ModelGatewayError("Claude detector scores failed consistency validation.")
    data["model_version"] = settings.CLAUDE_MODEL
    return data

async def evaluate_preservation(source: str, output: str) -> dict[str, Any]:
    """Second-pass semantic/factual review; advisory only, not proof."""
    prompt = """You are CLARA's conservative quality reviewer. Compare SOURCE and REVISED TEXT.
Check whether the revised text preserves meaning, factual claims, named entities, numbers, dates,
units, negations, conditions, scope and certainty. Do not reward style.
Return exactly one JSON object:
{\"meaning_status\":\"preserved\"|\"possible_change\"|\"uncertain\",
 \"factual_status\":\"consistent\"|\"possible_change\"|\"uncertain\",
 \"review_required\":true|false, \"changed_facts\":[\"brief specific item\"], \"notes\":\"brief explanation\"}
Set review_required true if an important detail may have changed or cannot be verified.
Do not invent discrepancies. This is an automated advisory review, not a guarantee."""
    partial = len(source) > 40000 or len(output) > 40000
    review_input = "SOURCE:\n" + source[:40000] + "\n\nREVISED TEXT:\n" + output[:40000]
    raw = await claude_message(system_prompt=prompt, user_text=review_input, temperature=0, max_tokens=900)
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"): cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        data = json.loads(cleaned)
    except (ValueError, TypeError) as exc:
        raise ModelGatewayError("Semantic review returned invalid structured data.") from exc
    if data.get("meaning_status") not in {"preserved", "possible_change", "uncertain"}:
        raise ModelGatewayError("Semantic review returned an invalid meaning status.")
    if data.get("factual_status") not in {"consistent", "possible_change", "uncertain"}:
        raise ModelGatewayError("Semantic review returned an invalid factual status.")
    changed = data.get("changed_facts", [])
    review_required = data.get("review_required", True)
    notes = data.get("notes", "")
    if not isinstance(changed, list) or any(not isinstance(x, str) for x in changed):
        raise ModelGatewayError("Semantic review returned invalid change details.")
    if not isinstance(review_required, bool) or not isinstance(notes, str):
        raise ModelGatewayError("Semantic review returned invalid review flags or notes.")
    return {"meaning_status": data["meaning_status"], "factual_status": data["factual_status"],
            "review_required": review_required or partial, "changed_facts": changed[:8],
            "notes": notes[:1000], "method": "second_pass_claude_review", "is_calibrated": False, "coverage": "partial" if partial else "full"}
