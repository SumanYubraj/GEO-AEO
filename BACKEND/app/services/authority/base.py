"""Shared contract for Brand Authority data providers (open item #2).

Swapping the free MVP provider (Open PageRank) for a paid vendor (Ahrefs/Moz)
later is one new class implementing fetch() + one Settings.AUTHORITY_PROVIDER
change -- scoring.py never touches this interface directly.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx


@dataclass
class AuthorityResult:
    score_raw: float | None       # provider's native scale
    score_normalized: int | None  # 0-100, what scoring.py consumes
    provider: str
    error: str | None = None


class AuthorityProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def fetch(self, client: httpx.AsyncClient, domains: list[str]) -> dict[str, AuthorityResult]:
        """domains -> AuthorityResult, batched in one call where the provider allows it."""
