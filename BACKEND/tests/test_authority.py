"""Covers the Brand Authority cache/degrade-gracefully logic in
services/authority, using a fake provider so no real network call is made."""
import asyncio

import pytest
from sqlmodel import Session, SQLModel, create_engine

from app.models import BrandAuthorityCache
from app.services.authority import get_cached_authority, refresh_authority
from app.services.authority.base import AuthorityProvider, AuthorityResult


class _FakeProvider(AuthorityProvider):
    name = "fake"

    def __init__(self, results: dict[str, AuthorityResult]):
        self._results = results

    def is_configured(self) -> bool:
        return True

    async def fetch(self, client, domains):
        return {d: self._results[d] for d in domains if d in self._results}


@pytest.fixture
def session():
    engine = create_engine("sqlite://")  # in-memory, fresh per test
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _refresh(session, domains, provider, monkeypatch):
    # Takes an optional session now, so the keyless proxy can be substituted when
    # no OPEN_PAGE_RANK_API_KEY is configured.
    monkeypatch.setattr("app.services.authority.get_authority_provider", lambda session=None: provider)
    asyncio.run(refresh_authority(session, domains))


def test_get_cached_authority_none_when_never_fetched(session):
    assert get_cached_authority(session, "acme.com") is None


def test_refresh_populates_cache_and_normalizes_score(session, monkeypatch):
    provider = _FakeProvider({"acme.com": AuthorityResult(score_raw=6.2, score_normalized=62, provider="fake")})
    _refresh(session, ["acme.com"], provider, monkeypatch)

    result = get_cached_authority(session, "acme.com")
    assert result.score_normalized == 62
    assert result.score_raw == 6.2


def test_refresh_no_data_degrades_gracefully_not_zero(session, monkeypatch):
    # Provider succeeded but had no data for this domain (e.g. too new/low-traffic).
    provider = _FakeProvider({"brand-new.com": AuthorityResult(score_raw=None, score_normalized=None, provider="fake")})
    _refresh(session, ["brand-new.com"], provider, monkeypatch)

    row = session.get(BrandAuthorityCache, "brand-new.com")
    assert row is not None
    assert row.score_normalized is None
    assert row.stale is True
    # scoring.py's build_scorecard treats score_normalized=None as "still pending"
    # -- never a misleading 0.


def test_refresh_failed_fetch_keeps_last_good_value(session, monkeypatch):
    from datetime import datetime, timedelta, timezone

    good = _FakeProvider({"acme.com": AuthorityResult(score_raw=7.0, score_normalized=70, provider="fake")})
    _refresh(session, ["acme.com"], good, monkeypatch)

    # Force the cache entry to look expired so the next refresh actually
    # re-fetches instead of short-circuiting on freshness.
    row = session.get(BrandAuthorityCache, "acme.com")
    row.fetched_at = datetime.now(timezone.utc) - timedelta(days=999)
    session.add(row)
    session.commit()

    failing = _FakeProvider({})  # simulates the domain missing from the response (call failed)
    _refresh(session, ["acme.com"], failing, monkeypatch)

    result = get_cached_authority(session, "acme.com")
    assert result.score_normalized == 70  # unchanged, not reverted to None/0
    row = session.get(BrandAuthorityCache, "acme.com")
    assert row.stale is True


def test_refresh_skips_domain_already_cached_and_fresh(session, monkeypatch):
    provider = _FakeProvider({"acme.com": AuthorityResult(score_raw=5.0, score_normalized=50, provider="fake")})
    _refresh(session, ["acme.com"], provider, monkeypatch)

    # Second refresh with a provider that would raise if called -- should be skipped
    # entirely since the cached row is fresh (within AUTHORITY_CACHE_DAYS).
    class _Explodes(_FakeProvider):
        async def fetch(self, client, domains):
            raise AssertionError("should not be called for a fresh cache entry")

    _refresh(session, ["acme.com"], _Explodes({}), monkeypatch)
    assert get_cached_authority(session, "acme.com").score_normalized == 50
