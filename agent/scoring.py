"""Final lead-scoring pass.

Runs once, after the call ends, on a (possibly heavier) model. Returns a strict
JSON object. We parse defensively: if the model wraps the JSON in fences or adds
stray prose, we still recover the object; if it's hopeless, we fall back to a
conservative "cold / unqualified" record so the row is always written.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from config import get_settings
from prompts import SCORING_SYSTEM_PROMPT

logger = logging.getLogger("agent.scoring")

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Last resort: grab the outermost {...} block.
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def _fallback(captured: dict[str, Any]) -> dict[str, Any]:
    return {
        "qualified": False,
        "score": "cold",
        "intent": captured.get("intent"),
        "property_type": captured.get("property_type"),
        "budget": captured.get("budget"),
        "location": captured.get("location"),
        "timeline": captured.get("timeline"),
        "financing": captured.get("financing"),
        "callback_time": captured.get("callback_time"),
        "consent": bool(captured.get("consent")),
        "summary": "Scoring model output could not be parsed; review the transcript manually.",
    }


def _normalize(result: dict[str, Any], captured: dict[str, Any]) -> dict[str, Any]:
    score = str(result.get("score", "cold")).lower().strip()
    if score not in {"hot", "warm", "cold"}:
        score = "cold"
    return {
        "qualified": bool(result.get("qualified", False)),
        "score": score,
        "intent": result.get("intent") or captured.get("intent"),
        "property_type": result.get("property_type") or captured.get("property_type"),
        "budget": result.get("budget") or captured.get("budget"),
        "location": result.get("location") or captured.get("location"),
        "timeline": result.get("timeline") or captured.get("timeline"),
        "financing": result.get("financing") or captured.get("financing"),
        "callback_time": result.get("callback_time") or captured.get("callback_time"),
        "consent": bool(result.get("consent", captured.get("consent", False))),
        "summary": result.get("summary") or "No summary produced.",
    }


def _user_payload(transcript: str, captured: dict[str, Any]) -> str:
    return (
        "Fields the agent captured during the call (may be incomplete):\n"
        f"{json.dumps(captured, indent=2)}\n\n"
        "Full call transcript:\n"
        f"{transcript}"
    )


async def _complete_google(prompt: str) -> str:
    from google import genai
    from google.genai import types

    s = get_settings()
    client = genai.Client(api_key=s.google_api_key)
    resp = await client.aio.models.generate_content(
        model=s.scoring_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SCORING_SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.2,
        ),
    )
    return resp.text or ""


async def _complete_openai(prompt: str) -> str:
    from openai import AsyncOpenAI

    s = get_settings()
    client = AsyncOpenAI(api_key=s.openai_api_key)
    resp = await client.chat.completions.create(
        model=s.scoring_model,
        messages=[
            {"role": "system", "content": SCORING_SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.2,
    )
    return resp.choices[0].message.content or ""


async def score_lead(transcript: str, captured: dict[str, Any]) -> dict[str, Any]:
    """Return the normalized scoring dict. Always returns something writeable."""
    s = get_settings()
    prompt = _user_payload(transcript, captured)
    try:
        if s.llm_provider == "openai":
            raw = await _complete_openai(prompt)
        else:
            raw = await _complete_google(prompt)
        parsed = _extract_json(raw)
        return _normalize(parsed, captured)
    except Exception as e:  # noqa: BLE001 — scoring must never break the pipeline
        logger.exception("Scoring pass failed: %s", e)
        return _fallback(captured)
