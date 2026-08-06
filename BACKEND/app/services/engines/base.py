"""Shared contract for AI-platform clients used by the Module A prompt executor.

Every client wraps exactly one HTTP call and never raises -- a failed call
(timeout, 4xx/5xx, malformed body) is reported via RawResponse.error so one
platform going down never aborts the rest of an analysis run.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx


@dataclass
class RawResponse:
    text: str
    latency_ms: int
    error: str | None = None


class EngineClient(ABC):
    platform: str  # "openai" | "gemini" | "perplexity"

    @abstractmethod
    def is_configured(self) -> bool:
        """True if the API key needed for this platform is set."""

    @abstractmethod
    async def ask(self, client: httpx.AsyncClient, prompt_text: str) -> RawResponse:
        ...
