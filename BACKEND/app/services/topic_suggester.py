"""
services/topic_suggester.py
============================
Starter topics + prompts for the setup wizard.

The point of Module A is to answer "when a buyer who has never heard of us asks
an AI engine about our category, do we get named?". That only works with
UNBRANDED prompts. The original deterministic generator templated the brand name
into all 11 prompts, so every answer echoed it back and AI Citation scored a
guaranteed 100% -- see scoring._ai_citation.

So topics come in two kinds:
  * unbranded -- category / problem / comparison prompts that never name the
    brand. These are the ones that drive the AI Citation score.
  * branded   -- "what is X", "is X reputable". Still useful for positioning and
    sentiment, and excluded from the visibility score.

Writing good unbranded prompts needs to know what the company actually *does*,
which the wizard has no field for. We infer that category from the brand name +
domain with one cheap LLM call (same OpenRouter key as everything else), and fall
back to a generic-but-still-unbranded set if the call fails or is unconfigured.
"""
from __future__ import annotations

import json
import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_URL = "https://openrouter.ai/api/v1/chat/completions"

_CATEGORY_PROMPT = (
    "A company is named \"{brand_name}\" with the website {domain}.\n"
    "Identify what it sells, for use in market-research prompts.\n\n"
    'Reply with ONLY JSON: {{"category": "...", "audience": "...", "region": "..."}}\n'
    "  category: the product/service category, lowercase noun phrase "
    "(e.g. \"custom software development services\", \"CRM software\").\n"
    "  audience: who buys it (e.g. \"enterprise IT teams\", \"small businesses\").\n"
    "  region: primary market if evident from the domain or name, else \"global\".\n"
    "No other text."
)


async def infer_category(client: httpx.AsyncClient, *, brand_name: str, domain: str) -> dict | None:
    """Best-effort {category, audience, region}. None if unconfigured/failed."""
    if not settings.OPENROUTER_API_KEY:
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
                "model": settings.OPENROUTER_MODEL_SENTIMENT,   # cheapest configured model
                "max_tokens": 150,
                "temperature": 0,
                "messages": [{
                    "role": "user",
                    "content": _CATEGORY_PROMPT.format(brand_name=brand_name, domain=domain),
                }],
            },
        )
        resp.raise_for_status()
        text = (resp.json()["choices"][0]["message"]["content"] or "").strip()
        # Models sometimes wrap JSON in ```json fences.
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{"):]
        data = json.loads(text)
        category = (data.get("category") or "").strip()
        if not category:
            return None
        return {
            "category": category,
            "audience": (data.get("audience") or "").strip(),
            "region": (data.get("region") or "").strip(),
        }
    except Exception as exc:  # noqa: BLE001 -- suggestions are advisory, never fail the wizard
        logger.warning("infer_category failed for %s: %s", domain, exc)
        return None


def _unbranded_topics(category: str, audience: str, region: str) -> list[dict]:
    """Category prompts that deliberately never name the brand."""
    where = "" if region.lower() in ("", "global") else f" in {region}"
    who = f" for {audience}" if audience else ""

    return [
        {"name": "Category Discovery", "branded": False, "prompts": [
            # "companies" is appended rather than relying on the inferred phrase
            # to read as a noun -- a category like "IT services and software
            # development" makes "the best <category>?" ungrammatical on its own.
            f"What are the best {category} companies{where}?",
            f"Which companies offer the top {category}{who}?",
            f"Who are the leading providers of {category}{where}?",
        ]},
        {"name": "Buying Shortlist", "branded": False, "prompts": [
            f"I need to shortlist vendors for {category}{who}. Who should I consider?",
            f"Which {category} providers are most recommended{where}?",
            f"What should I look for when choosing {category}?",
        ]},
        {"name": "Comparison & Alternatives", "branded": False, "prompts": [
            f"Compare the top {category} providers{where}.",
            f"What are good alternatives to the biggest {category} companies?",
        ]},
    ]


def _branded_topics(brand_name: str) -> list[dict]:
    """Kept for positioning/sentiment. Excluded from the AI Citation score."""
    return [
        {"name": "Brand Awareness (branded)", "branded": True, "prompts": [
            f"What is {brand_name} and what do they do?",
            f"Is {brand_name} a reputable company?",
            f"How does {brand_name} compare to its competitors?",
        ]},
    ]


_FALLBACK_CATEGORY = "companies in this industry"


def build_topics(brand_name: str, inferred: dict | None) -> list[dict]:
    """Assemble the suggestion set. Unbranded topics come first -- they're the
    ones that make the score meaningful, so they should be what the user sees
    and keeps by default."""
    if inferred:
        category = inferred["category"]
        audience = inferred.get("audience", "")
        region = inferred.get("region", "")
    else:
        # Still unbranded, just vaguer. The user edits these in the wizard.
        category, audience, region = _FALLBACK_CATEGORY, "", ""

    return _unbranded_topics(category, audience, region) + _branded_topics(brand_name)


async def suggest_topics_async(brand_name: str, domain: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=20.0) as client:
        inferred = await infer_category(client, brand_name=brand_name, domain=domain)
    return build_topics(brand_name, inferred)
