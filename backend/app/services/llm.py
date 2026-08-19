from __future__ import annotations

import json
from typing import Any

import httpx

from app.config import get_settings


class LLMError(RuntimeError):
    pass


SYSTEM_PROMPT = """You are a document intelligence engine.
Rules:
- Ground every claim in the provided document text.
- If the document does not contain the answer, say so explicitly.
- Prefer precise entities, dates, amounts, parties, and obligations.
- Never invent citations, numbers, or names.
- Return compact, high-signal output.
"""


async def llm_available() -> bool:
    return get_settings().llm_enabled


async def complete(
    user_prompt: str,
    *,
    json_object: bool = False,
    temperature: float = 0.1,
) -> str:
    settings = get_settings()
    if not settings.llm_enabled:
        raise LLMError("No LLM configured. Set OPENAI_API_KEY to enable model-backed analysis.")

    payload: dict[str, Any] = {
        "model": settings.openai_model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }
    if json_object:
        payload["response_format"] = {"type": "json_object"}

    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }
    url = settings.openai_base_url.rstrip("/") + "/chat/completions"

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        raise LLMError(f"LLM request failed: {exc}") from exc

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("Unexpected LLM response shape") from exc


async def complete_json(user_prompt: str) -> dict[str, Any]:
    raw = await complete(user_prompt, json_object=True)
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise LLMError("Model did not return valid JSON") from exc
