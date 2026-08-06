"""Integration tests for services/visibility.py's aggregation functions,
using synthetic PromptExecution rows in an in-memory SQLite DB."""
import json
from datetime import datetime, timezone

import pytest
from sqlmodel import Session, SQLModel, create_engine

from app import services
from app.models import AnalysisRun, Prompt, PromptExecution, RunStatus, Topic
from app.schemas import TopicIn
from app.services import visibility as svc


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def setup(session):
    user, _ = services.register(session, email="a@b.com", password="hunter2pass", org_name="Acme Org")
    brand = services.create_owned_brand(session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None)
    services.add_competitor(session, org_id=user.org_id, owned_brand=brand, name="Globex", domain="globex.com")

    services.save_topics(session, brand=brand, topics=[
        _T("Brand Awareness", ["What is Acme and what do they do exactly?"]),
        _T("Alternatives", ["What are the best alternatives to Acme software?"]),
    ])
    topics = services.get_topics_with_prompts(session, brand.id)
    prompts = [p for _, ps in topics for p in ps]

    run = AnalysisRun(brand_id=brand.id, status=RunStatus.completed, total_prompts=4, completed_prompts=4)
    session.add(run)
    session.commit()
    session.refresh(run)

    return {"org_id": user.org_id, "brand": brand, "run": run, "prompts": prompts}


def _T(name, prompts):
    """Builds a TopicIn the same way the API layer does -- exercises the real
    id-preserving/string-coercion validation instead of a hand-rolled stand-in."""
    return TopicIn(name=name, prompts=prompts)


def _exec(run_id, prompt_id, *, platform="openai", status="mentioned",
          mentioned=None, cited=None, when=None):
    return PromptExecution(
        run_id=run_id, prompt_id=prompt_id, platform=platform, status=status,
        mentioned_brands=json.dumps(mentioned or []),
        cited_urls=json.dumps(cited or []),
        executed_at=when or datetime.now(timezone.utc),
    )


def test_share_of_voice_splits_mentions_across_owned_and_competitor(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    session.add(_exec(run.id, prompts[0].id, status="mentioned", mentioned=["Acme"]))
    session.add(_exec(run.id, prompts[1].id, status="competitors_only", mentioned=["Globex"]))
    session.commit()

    result = svc.share_of_voice(session, brand.id, setup["org_id"])
    by_brand = {r["brand"]: r for r in result["rows"]}
    assert by_brand["Acme"]["mentions"] == 1
    assert by_brand["Globex"]["mentions"] == 1
    assert by_brand["Acme"]["shareOfVoice"] == 50.0
    assert by_brand["Globex"]["shareOfVoice"] == 50.0


def test_competitors_overview_visibility_percent(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    session.add(_exec(run.id, prompts[0].id, status="mentioned", mentioned=["Acme"]))
    session.add(_exec(run.id, prompts[1].id, status="not_mentioned"))
    session.commit()

    result = svc.competitors_overview(session, brand.id, setup["org_id"])
    owner_row = next(r for r in result["rows"] if r["isOwner"])
    assert owner_row["visibility"] == 50.0  # mentioned in 1 of 2 valid executions


def test_competitors_overview_reports_zero_when_no_executions(session, setup):
    # Regression: totalExecutions must report the real count (0), not the
    # internal div-by-zero guard value.
    brand = setup["brand"]
    result = svc.competitors_overview(session, brand.id, setup["org_id"])
    assert result["totalExecutions"] == 0
    assert all(r["visibility"] == 0.0 for r in result["rows"])


def test_missed_coverage_only_lists_prompts_never_mentioned(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    # prompt 0: mentioned on one platform -> not missed
    session.add(_exec(run.id, prompts[0].id, platform="openai", status="mentioned", mentioned=["Acme"]))
    session.add(_exec(run.id, prompts[0].id, platform="gemini", status="not_mentioned"))
    # prompt 1: never mentioned on any platform -> missed
    session.add(_exec(run.id, prompts[1].id, platform="openai", status="not_mentioned"))
    session.commit()

    result = svc.missed_coverage(session, brand.id, setup["org_id"])
    missed_ids = {r["promptId"] for r in result["rows"]}
    assert prompts[1].id in missed_ids
    assert prompts[0].id not in missed_ids


def test_citation_categories_and_top_domains(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    cited = [
        {"url": "https://acme.com/pricing", "domain": "acme.com", "type": "website", "citation_category": "owned"},
        {"url": "https://techcrunch.com/x", "domain": "techcrunch.com", "type": "website", "citation_category": "earned"},
        {"url": "https://techcrunch.com/y", "domain": "techcrunch.com", "type": "news", "citation_category": "earned"},
    ]
    session.add(_exec(run.id, prompts[0].id, status="mentioned", mentioned=["Acme"], cited=cited))
    session.commit()

    categories = svc.citation_categories(session, brand.id, setup["org_id"])
    by_cat = {c["category"]: c for c in categories["categories"]}
    assert by_cat["earned"]["count"] == 2
    assert by_cat["owned"]["count"] == 1

    domains = svc.top_citation_domains(session, brand.id, setup["org_id"])
    top = domains["rows"][0]
    assert top["domain"] == "techcrunch.com"
    assert top["citations"] == 2


def test_period_window_excludes_old_executions(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    old = datetime(2020, 1, 1, tzinfo=timezone.utc)
    session.add(_exec(run.id, prompts[0].id, status="mentioned", mentioned=["Acme"], when=old))
    session.commit()

    recent_only = svc.share_of_voice(session, brand.id, setup["org_id"], days=30)
    assert recent_only["totalExecutions"] == 0

    all_time = svc.share_of_voice(session, brand.id, setup["org_id"], days=None)
    assert all_time["totalExecutions"] == 1


def test_prompt_detail_includes_executions(session, setup):
    run, brand, prompts = setup["run"], setup["brand"], setup["prompts"]
    session.add(_exec(run.id, prompts[0].id, status="mentioned", mentioned=["Acme"]))
    session.commit()

    detail = svc.prompt_detail(session, prompts[0].id, setup["org_id"])
    assert detail["id"] == prompts[0].id
    assert len(detail["executions"]) == 1
    assert detail["executions"][0]["status"] == "mentioned"


def test_create_update_archive_prompt_roundtrip(session, setup):
    brand, org_id = setup["brand"], setup["org_id"]
    topic_id = setup["prompts"][0].topic_id

    created = svc.create_prompt(session, topic_id=topic_id, text="Is Acme good for small teams?", org_id=org_id)
    assert created["status"] == "active"

    updated = svc.update_prompt(session, created["id"], org_id, status="paused")
    assert updated["status"] == "paused"

    archived = svc.archive_prompt(session, created["id"], org_id)
    assert archived["status"] == "archived"
    # Archive is never a hard delete -- the row (and its future execution
    # history) must still resolve.
    row = session.get(Prompt, created["id"])
    assert row is not None
    assert row.status == "archived"
