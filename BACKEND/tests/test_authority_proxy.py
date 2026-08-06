"""The keyless Brand Authority estimate (authority/proxy.py) -- used when no
OPEN_PAGE_RANK_API_KEY is configured, so the dimension can score instead of
sitting on "pending" forever."""
import asyncio
import json

import pytest
from sqlmodel import Session, SQLModel, create_engine

from app import services
from app.models import AnalysisRun, PromptExecution, RunStatus
from app.services.authority import get_authority_provider
from app.services.authority.proxy import (
    HIGH_AUTHORITY_REFERENCE_DOMAINS,
    CitationProxyProvider,
    estimate_from_citations,
    gather_citation_evidence,
)


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def brand(session):
    user, _ = services.register(session, email="a@b.com", password="hunter2pass", org_name="Acme Org")
    return services.create_owned_brand(
        session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None,
    )


def _cite(domain, category):
    return {"url": f"https://{domain}/x", "domain": domain, "type": "website",
            "citation_category": category, "is_primary_mention": False}


def _completed_run_with(session, brand, cites: list[dict], *, status="mentioned") -> AnalysisRun:
    run = AnalysisRun(brand_id=brand.id, status=RunStatus.completed, total_prompts=1, completed_prompts=1)
    session.add(run)
    session.commit()
    session.refresh(run)
    session.add(PromptExecution(
        run_id=run.id, prompt_id="p1", platform="openai", status=status,
        cited_urls=json.dumps(cites),
    ))
    session.commit()
    return run


# ---------------------------------------------------------------- pure scoring


def test_score_rises_with_earned_domain_breadth():
    low, _ = estimate_from_citations(earned_domains={"a.com"}, owned_cited=False, reference_domains=set())
    high, _ = estimate_from_citations(
        earned_domains={f"d{i}.com" for i in range(40)}, owned_cited=False, reference_domains=set(),
    )
    assert low < high
    assert high == 35   # breadth saturated, no references, own site not cited


def test_breadth_alone_cannot_max_the_score():
    """Breadth is the noisiest signal, so it must be capped well below 100 --
    otherwise one run returning many unrelated domains pegs the dimension."""
    score, _ = estimate_from_citations(
        earned_domains={f"d{i}.com" for i in range(500)}, owned_cited=False, reference_domains=set(),
    )
    assert score <= 40


def test_high_authority_references_and_owned_citation_both_add():
    base, _ = estimate_from_citations(earned_domains={"a.com"}, owned_cited=False, reference_domains=set())
    with_refs, _ = estimate_from_citations(
        earned_domains={"a.com"}, owned_cited=False,
        reference_domains={"g2.com", "clutch.co", "linkedin.com", "capterra.com", "trustpilot.com"},
    )
    with_owned, _ = estimate_from_citations(
        earned_domains={"a.com"}, owned_cited=True, reference_domains=set(),
    )
    assert with_refs == base + 45
    assert with_owned == base + 20


def test_score_never_exceeds_100():
    score, _ = estimate_from_citations(
        earned_domains={f"d{i}.com" for i in range(200)}, owned_cited=True,
        reference_domains=set(HIGH_AUTHORITY_REFERENCE_DOMAINS),
    )
    assert score == 100


def test_summary_reports_the_underlying_evidence():
    _, summary = estimate_from_citations(
        earned_domains={"a.com"}, owned_cited=True, reference_domains=set(),
    )
    assert "1 referring domain(s)" in summary
    assert "own site cited" in summary


def test_scoring_layer_labels_the_estimate_as_such():
    """The "this is an estimate" disclosure lives in scoring._brand_authority so
    it's stated once, next to the provider name, rather than baked into every
    provider's summary string."""
    from app.services.authority.base import AuthorityResult
    from app.services.scoring import _brand_authority

    _, summary, findings = _brand_authority(
        AuthorityResult(score_raw=None, score_normalized=42, provider="citation_proxy")
    )
    assert "estimated from AI citations" in summary
    assert any("estimate, not measured backlink data" in f.title for f in findings)


def test_scoring_layer_labels_real_provider_differently():
    from app.services.authority.base import AuthorityResult
    from app.services.scoring import _brand_authority

    _, summary, findings = _brand_authority(
        AuthorityResult(score_raw=5.5, score_normalized=55, provider="open_page_rank")
    )
    assert "Open PageRank" in summary
    assert not any("estimate" in f.title for f in findings)


# ---------------------------------------------------------------- DB evidence


def test_gather_evidence_returns_none_without_any_analysis_run(session, brand):
    assert gather_citation_evidence(session, "acme.com") is None


def test_gather_evidence_returns_none_for_unknown_domain(session, brand):
    assert gather_citation_evidence(session, "nobody.example") is None


def test_gather_evidence_splits_owned_earned_and_references(session, brand):
    _completed_run_with(session, brand, [
        _cite("acme.com", "owned"),
        _cite("techcrunch.com", "earned"),
        _cite("g2.com", "earned"),
        _cite("linkedin.com", "social"),
    ])
    ev = gather_citation_evidence(session, "acme.com")
    assert ev["owned_cited"] is True
    assert ev["earned_domains"] == {"techcrunch.com", "g2.com", "linkedin.com"}
    assert ev["reference_domains"] == {"g2.com", "linkedin.com"}


def test_gather_evidence_ignores_competitor_citations(session, brand):
    _completed_run_with(session, brand, [_cite("globex.com", "competitor")])
    # Only a competitor was cited -- that says nothing about Acme's authority.
    assert gather_citation_evidence(session, "acme.com") is None


def test_gather_evidence_ignores_responses_that_never_named_the_brand(session, brand):
    """Regression: an unbranded answer ("best CRM tools") cites whoever ranks for
    the category. Live, that fed 80 unrelated domains -- Capgemini, Belitsoft --
    into the estimate and pegged it at 100. Only mentioned responses count."""
    _completed_run_with(
        session, brand,
        [_cite(f"unrelated{i}.com", "earned") for i in range(50)],
        status="not_mentioned",
    )
    assert gather_citation_evidence(session, "acme.com") is None


# ---------------------------------------------------------------- provider


def test_provider_stays_pending_when_no_citation_data(session, brand):
    result = asyncio.run(CitationProxyProvider(session).fetch(None, ["acme.com"]))["acme.com"]
    # Must not invent a 0 -- that would wrongly tank the overall GEO score.
    assert result.score_normalized is None
    assert result.error is not None


def test_provider_scores_and_labels_itself(session, brand):
    _completed_run_with(session, brand, [_cite("acme.com", "owned"), _cite("g2.com", "earned")])
    result = asyncio.run(CitationProxyProvider(session).fetch(None, ["acme.com"]))["acme.com"]
    assert result.score_normalized > 0
    assert result.provider == "citation_proxy"
    # No native scale, so raw stays None rather than faking an "x/10" rank.
    assert result.score_raw is None


def test_falls_back_to_proxy_when_open_page_rank_key_absent(session, monkeypatch):
    monkeypatch.setattr("app.config.settings.OPEN_PAGE_RANK_API_KEY", None)
    assert get_authority_provider(session).name == "citation_proxy"


def test_prefers_open_page_rank_when_key_present(session, monkeypatch):
    monkeypatch.setattr("app.config.settings.OPEN_PAGE_RANK_API_KEY", "test-key")
    assert get_authority_provider(session).name == "open_page_rank"
