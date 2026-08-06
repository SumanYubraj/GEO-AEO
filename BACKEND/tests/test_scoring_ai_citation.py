"""Covers the Module A wiring added to scoring.py -- build_scorecard's new
optional ai_executions/brand_authority params, and the two new scorer
functions. Existing dimension scorers (_content_credibility etc.) are
untouched and not re-tested here."""
from types import SimpleNamespace

from app.services.scoring import _ai_citation, _brand_authority, build_scorecard


def _good_page(**overrides):
    defaults = dict(
        error=None, status_code=200, has_author=True, has_statistics=True,
        has_date=True, has_ext_links=True, word_count=500, has_schema_org=True,
        schema_types='["Organization"]', is_https=True, canonical_url="https://acme.com/",
        h1_count=1, load_time_ms=400,
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _execution(status, *, branded=False):
    """branded=True means the prompt named the brand, so the answer echoing it
    back proves nothing -- _ai_citation must exclude these."""
    return SimpleNamespace(status=status, prompt_branded=branded)


class _Authority:
    def __init__(self, score_normalized, score_raw=5.0, provider="open_page_rank"):
        self.score_normalized = score_normalized
        self.score_raw = score_raw
        self.provider = provider


def test_ai_citation_dimension_pending_without_executions():
    card = build_scorecard([_good_page()])
    dim = next(d for d in card.dimensions if d.key == "ai_citation")
    assert dim.status == "pending"
    assert dim.score is None


def test_ai_citation_dimension_scored_with_executions():
    executions = [_execution("mentioned")] * 3 + [_execution("not_mentioned")]
    card = build_scorecard([_good_page()], ai_executions=executions)
    dim = next(d for d in card.dimensions if d.key == "ai_citation")
    assert dim.status == "scored"
    assert dim.score == 75  # 3/4 mentioned


def test_ai_citation_scorer_ignores_errored_executions_in_denominator():
    executions = [_execution("mentioned"), _execution("not_mentioned"), _execution("error")]
    score, summary, _ = _ai_citation(executions)
    assert score == 50  # 1 mentioned / 2 valid (error excluded)
    assert "1/2" in summary


def test_ai_citation_excludes_branded_prompts_from_the_score():
    """The live bug: 11 branded prompts x 3 platforms all echoed the brand name
    back, scoring a structural 100%. Branded rows must not count."""
    executions = (
        [_execution("mentioned", branded=True)] * 6      # would have forced 100%
        + [_execution("mentioned"), _execution("not_mentioned")]
    )
    score, summary, _ = _ai_citation(executions)
    assert score == 50  # 1 of 2 *unbranded*, branded rows ignored
    assert "6 branded prompt(s) excluded" in summary


def test_ai_citation_pending_when_every_prompt_is_branded():
    executions = [_execution("mentioned", branded=True)] * 3
    score, summary, findings = _ai_citation(executions)
    assert score is None       # unscorable, not 100%
    assert findings == []
    assert "No unbranded prompts" in summary


def test_ai_citation_dimension_pending_when_only_branded_executions_exist():
    card = build_scorecard([_good_page()], ai_executions=[_execution("mentioned", branded=True)])
    dim = next(d for d in card.dimensions if d.key == "ai_citation")
    assert dim.status == "pending"
    assert dim.score is None
    assert "don't mention your brand" in dim.pending_reason
    # ...and the "measure your AI citations" nudge should still be offered.
    assert any(a.dimension == "ai_citation" for a in card.actions)


def test_ai_citation_flags_competitors_outranking_you():
    executions = [_execution("competitors_only")] * 3 + [_execution("mentioned")] * 2
    score, summary, findings = _ai_citation(executions)
    assert score == 40
    assert "competitors only in 3" in summary
    assert any(f.severity == "medium" and "Competitors named more often" in f.title for f in findings)


def test_brand_authority_dimension_pending_without_result():
    card = build_scorecard([_good_page()])
    dim = next(d for d in card.dimensions if d.key == "brand_authority")
    assert dim.status == "pending"


def test_brand_authority_dimension_scored_with_result():
    card = build_scorecard([_good_page()], brand_authority=_Authority(score_normalized=62))
    dim = next(d for d in card.dimensions if d.key == "brand_authority")
    assert dim.status == "scored"
    assert dim.score == 62


def test_brand_authority_scorer_low_score_raises_finding():
    score, summary, findings = _brand_authority(_Authority(score_normalized=10))
    assert score == 10
    assert any(f.dimension == "brand_authority" and f.severity == "medium" for f in findings)


def test_measure_citations_nudge_only_shown_while_pending():
    pending_card = build_scorecard([_good_page(has_statistics=False)])
    scored_card = build_scorecard(
        [_good_page(has_statistics=False)],
        ai_executions=[_execution("mentioned")],
    )
    assert any(a.dimension == "ai_citation" for a in pending_card.actions)
    assert not any(a.dimension == "ai_citation" for a in scored_card.actions)
