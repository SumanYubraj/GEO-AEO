"""
services/citation_judge.py
============================
Re-checks ONE regex "mentioned" match (parser.py's whole-word name match)
against the brand's CompanyProfile: is this a genuine, on-topic reference to
THIS company, or something the string match can't tell apart from a real
citation -- a namesake collision (a different "Auriga"), a dismissive/
comparison aside ("unlike Acme, ..."), or an unrelated listing?

Deliberately isolated from parser.py, exactly like sentiment.py: the core
mention-detection path never depends on this flag or on OPENROUTER_API_KEY
being set, and a judge failure never turns a real match into a missing one --
see judge_mention()'s except clause.

Beta-gated behind settings.CITATION_JUDGE_ENABLED. Its verdict is stored
(CitationVerdict) but NOT read by scoring.py yet -- that wiring is a follow-up
once BACKEND/eval_citation_judge.py's labelled-sample pass shows it agrees
with human judgement, the same bar sentiment.py is held to.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_URL = "https://openrouter.ai/api/v1/chat/completions"

_JUDGE_PROMPT = (
    "You are verifying whether an AI engine's answer genuinely refers to a specific "
    "company, or only appears to because of a name match.\n\n"
    "Company profile (what {brand_name} actually is):\n{company_summary}\n\n"
    "A user asked an AI assistant:\n\"{prompt_text}\"\n\n"
    "The assistant's answer (excerpt around the mention of \"{brand_name}\"):\n"
    "\"{excerpt}\"\n\n"
    "Question: given the company profile above, does this excerpt genuinely and "
    "specifically refer to THIS company, presented as relevant to what was asked? "
    "Answer \"no\" if it is a different company that happens to share the name, a "
    "dismissive or comparison-only aside, or an unrelated/incidental mention.\n\n"
    'Reply with ONLY JSON: {{"onTopic": true|false, "confidence": 0.0-1.0, '
    '"reasoning": "one short sentence"}}. No other text.'
)

_EXCERPT_WINDOW = 600  # chars of context on each side of the match, for a focused excerpt


@dataclass
class Verdict:
    on_topic: bool
    confidence: float
    reasoning: str
    model: str


def _excerpt_around(text: str, brand_name: str) -> str:
    """A focused window around the brand's first mention, rather than the whole
    response -- keeps the judge prompt short and its attention on the relevant
    passage instead of unrelated parts of a long answer."""
    idx = text.lower().find(brand_name.lower())
    if idx == -1:
        return text[:_EXCERPT_WINDOW * 2]
    start = max(0, idx - _EXCERPT_WINDOW)
    end = min(len(text), idx + len(brand_name) + _EXCERPT_WINDOW)
    return text[start:end]


async def judge_mention(client: httpx.AsyncClient, *, brand_name: str, company_summary: str,
                        prompt_text: str, response_text: str) -> Verdict | None:
    """None if disabled, unconfigured, or the call/parse failed -- never raises.
    Caller (orchestrator) treats None exactly like "not yet judged"."""
    if not settings.CITATION_JUDGE_ENABLED or not settings.OPENROUTER_API_KEY:
        return None
    try:
        excerpt = _excerpt_around(response_text, brand_name)
        resp = await client.post(
            _URL,
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://airpulse.local",
                "X-Title": "Auriga GEO",
            },
            json={
                "model": settings.OPENROUTER_MODEL_JUDGE,
                "max_tokens": 150,
                "temperature": 0,
                "messages": [{
                    "role": "user",
                    "content": _JUDGE_PROMPT.format(
                        brand_name=brand_name, company_summary=company_summary[:1200],
                        prompt_text=prompt_text[:500], excerpt=excerpt,
                    ),
                }],
            },
        )
        resp.raise_for_status()
        text = (resp.json()["choices"][0]["message"]["content"] or "").strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text[text.find("{"):]
        data = json.loads(text)
        on_topic = bool(data.get("onTopic"))
        confidence = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
        reasoning = str(data.get("reasoning", ""))[:500]
        return Verdict(on_topic=on_topic, confidence=confidence, reasoning=reasoning,
                       model=settings.OPENROUTER_MODEL_JUDGE)
    except Exception as exc:  # noqa: BLE001 -- the judge is advisory, never fails the run
        logger.warning("citation judge failed for %s: %s", brand_name, exc)
        return None
