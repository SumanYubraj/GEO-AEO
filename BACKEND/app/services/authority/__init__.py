"""
services/authority/__init__.py
===============================
Brand Authority lookups, cached in BrandAuthorityCache (keyed on domain, not
brand_id -- DA barely changes, and competitor domains are shared across orgs
so one row serves everyone tracking that competitor).

scoring.py stays network-free per its own docstring contract: it only ever
reads via get_cached_authority(). Fetching/refreshing happens here, called
from a background task (see refresh_authority_sync, wired into
services/geo_audit.py's trigger_audit_crawl).
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
from sqlmodel import Session

from app.config import settings
from app.models import BrandAuthorityCache
from app.services.authority.base import AuthorityProvider, AuthorityResult
from app.services.authority.open_page_rank import OpenPageRankProvider

_PROVIDERS: dict[str, AuthorityProvider] = {"open_page_rank": OpenPageRankProvider()}


def get_authority_provider(session: Session | None = None,
                           owned_brand_id: str | None = None) -> AuthorityProvider:
    """Preferred provider, else the keyless proxy.

    Open PageRank gives real link-graph data but needs a (free) API key. When
    that key is absent the proxy estimates authority from citation evidence we
    already have, so Brand Authority scores instead of being stuck on "pending"
    indefinitely. Whichever ran is recorded in BrandAuthorityCache.provider and
    labelled in the UI.

    owned_brand_id tells the proxy whose analysis run to use as the citation
    corpus -- it scores that brand and every tracked competitor from the same
    set of answers. Open PageRank ignores it (it queries a live link graph, so
    it needs no local corpus).
    """
    configured = _PROVIDERS.get(settings.AUTHORITY_PROVIDER)
    if configured is not None and configured.is_configured():
        return configured
    if session is not None:
        from app.services.authority.proxy import CitationProxyProvider
        return CitationProxyProvider(session, owned_brand_id)
    return configured or OpenPageRankProvider()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _is_stale(cache: BrandAuthorityCache) -> bool:
    age = datetime.now(timezone.utc) - _aware(cache.fetched_at)
    return age > timedelta(days=settings.AUTHORITY_CACHE_DAYS)


def get_cached_authority(session: Session, domain: str) -> AuthorityResult | None:
    """Read-only cache lookup -- used by the scoring wiring. Returns None if
    this domain has never been successfully fetched (dimension shows "pending")."""
    row = session.get(BrandAuthorityCache, domain)
    if row is None:
        return None
    return AuthorityResult(score_raw=row.score_raw, score_normalized=row.score_normalized, provider=row.provider)


async def refresh_authority(session: Session, domains: list[str],
                            owned_brand_id: str | None = None) -> None:
    """Fetch + cache authority for any domain missing or past AUTHORITY_CACHE_DAYS."""
    to_fetch = [d for d in domains if _needs_refresh(session, d)]
    if not to_fetch:
        return

    provider = get_authority_provider(session, owned_brand_id)
    async with httpx.AsyncClient(timeout=15.0) as client:
        results = await provider.fetch(client, to_fetch)

    for domain in to_fetch:
        result = results.get(domain)
        row = session.get(BrandAuthorityCache, domain)
        if result is None or result.error is not None:
            # Fetch failed -- keep the last good value (mark stale) rather
            # than ever reverting a domain to a misleading 0.
            if row is not None:
                row.stale = True
                session.add(row)
            continue
        if row is None:
            row = BrandAuthorityCache(domain=domain)
        row.provider = result.provider
        row.score_raw = result.score_raw
        row.score_normalized = result.score_normalized
        row.fetched_at = datetime.now(timezone.utc)
        row.stale = result.score_normalized is None  # provider had no data for this domain
        session.add(row)
    session.commit()


def refresh_authority_sync(session: Session, domains: list[str],
                           owned_brand_id: str | None = None) -> None:
    """Sync wrapper -- called inside a FastAPI BackgroundTask, mirrors
    services/engines/orchestrator.run_analysis's asyncio.run() pattern."""
    asyncio.run(refresh_authority(session, domains, owned_brand_id))


def _needs_refresh(session: Session, domain: str) -> bool:
    row = session.get(BrandAuthorityCache, domain)
    if row is None:
        return True
    if row.provider == "citation_proxy":
        # The proxy is derived from PromptExecution rows, which change on every
        # analysis run, and recomputing costs nothing (local query, no API call).
        # Applying the 30-day TTL meant for real DA data would pin the estimate
        # to whatever the first run happened to see.
        return True
    return _is_stale(row)


__all__ = [
    "AuthorityResult", "get_authority_provider", "get_cached_authority",
    "refresh_authority", "refresh_authority_sync",
]
