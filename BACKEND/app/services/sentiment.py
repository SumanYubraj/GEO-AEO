"""
services/sentiment.py
======================
Sentiment classifier (Claude-as-judge, Beta-gated -- open item #1). Only
called from services/engines/orchestrator.py when
settings.SENTIMENT_BETA_ENABLED is True; PromptExecution.sentiment stays None
otherwise. Deliberately isolated from parser.py so the core mention/citation
path never depends on this flag.

Routed through OpenRouter like the prompt-executor engines, so the same single
OPENROUTER_API_KEY covers it -- no separate Anthropic key needed.

Per the PRD risk register this should only be flipped on in production after
a manual eval (~500 samples, target >=70% agreement with human judgement) --
that eval is out of scope for this module.
"""
from __future__ import annotations

import json

import httpx

from app.config import settings

_URL = "https://openrouter.ai/api/v1/chat/completions"
_VALID = {"positive", "neutral", "negative"}

_PROMPT = (
    "You are classifying the sentiment of an AI engine's response toward a specific brand.\n"
    "Brand: {brand_name}\n"
    "AI response:\n{response_text}\n\n"
    'Reply with ONLY a JSON object: {{"sentiment": "positive" | "neutral" | "negative"}}. '
    "No other text."
)


async def classify_sentiment(client: httpx.AsyncClient, *, brand_name: str, response_text: str) -> str | None:
    """Returns "positive" | "neutral" | "negative", or None if disabled,
    unconfigured, or the call/parse failed -- never raises."""
    if not settings.SENTIMENT_BETA_ENABLED or not settings.OPENROUTER_API_KEY:
        return None
    try:
        resp = await client.post(
            _URL,
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://airpulse.local",
                "X-Title": "Auriga GEO",
            },
            json={
                "model": settings.OPENROUTER_MODEL_SENTIMENT,
                "max_tokens": 20,
                "temperature": 0,
                "messages": [{
                    "role": "user",
                    "content": _PROMPT.format(brand_name=brand_name, response_text=response_text[:4000]),
                }],
            },
        )
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"] or ""
        sentiment = json.loads(text.strip().strip("`")).get("sentiment")
        return sentiment if sentiment in _VALID else None
    except Exception:  # noqa: BLE001 -- sentiment is a nice-to-have, never fails the run
        return None
