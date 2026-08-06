"""
services/engines/openrouter.py
===============================
One client class for every tracked AI platform.

All platforms are reached through OpenRouter's OpenAI-compatible
/chat/completions endpoint, so a single OPENROUTER_API_KEY covers OpenAI,
Gemini and Perplexity -- only the `model` slug differs. The `platform` label is
what the product reports on (per-platform visibility), so it stays distinct
from the transport.

Citations: OpenRouter returns web citations (Perplexity, and any other
search-grounded model) as choices[0].message.annotations[] entries of type
"url_citation" -- NOT the top-level `citations` array Perplexity's own API uses.
We append those URLs to the response text so parser.py's URL regex picks them up
with no special-casing downstream.
"""
from __future__ import annotations

import time

import httpx

from app.config import settings
from app.services.engines.base import EngineClient, RawResponse

_URL = "https://openrouter.ai/api/v1/chat/completions"


def _citation_urls(message: dict) -> list[str]:
    out: list[str] = []
    for ann in message.get("annotations") or []:
        if ann.get("type") == "url_citation":
            url = (ann.get("url_citation") or {}).get("url")
            if url:
                out.append(url)
    return out


class OpenRouterClient(EngineClient):
    def __init__(self, platform: str, model: str) -> None:
        self.platform = platform
        self.model = model

    def is_configured(self) -> bool:
        return bool(settings.OPENROUTER_API_KEY and self.model)

    def _payload(self, prompt_text: str) -> dict:
        body: dict = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt_text}],
            "temperature": 0.3,
        }
        if settings.OPENROUTER_WEB_SEARCH:
            # The `web` plugin works across providers and, unlike the `:online`
            # model-slug suffix, lets us set max_results. Perplexity searches
            # natively, but routing it through the same plugin keeps citations in
            # one shape (message.annotations) for every platform.
            body["plugins"] = [{
                "id": "web",
                "max_results": settings.OPENROUTER_WEB_SEARCH_RESULTS,
            }]
        return body

    async def ask(self, client: httpx.AsyncClient, prompt_text: str) -> RawResponse:
        start = time.monotonic()
        try:
            resp = await client.post(
                _URL,
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    # Optional OpenRouter attribution headers.
                    "HTTP-Referer": "https://airpulse.local",
                    "X-Title": "Auriga GEO",
                },
                json=self._payload(prompt_text),
            )
            resp.raise_for_status()
            body = resp.json()

            # OpenRouter surfaces upstream provider failures as a 200 with an
            # `error` object rather than an HTTP error status.
            if "error" in body and not body.get("choices"):
                msg = (body.get("error") or {}).get("message") or "openrouter error"
                return RawResponse(
                    text="", latency_ms=round((time.monotonic() - start) * 1000), error=str(msg),
                )

            message = body["choices"][0]["message"]
            text = message.get("content") or ""

            citations = _citation_urls(message)
            if citations:
                text += "\n\nSources:\n" + "\n".join(citations)

            return RawResponse(text=text, latency_ms=round((time.monotonic() - start) * 1000))
        except Exception as exc:  # noqa: BLE001 -- never let one platform's failure abort the run
            return RawResponse(
                text="", latency_ms=round((time.monotonic() - start) * 1000), error=str(exc),
            )
