"""The AI Prompt Executor must never report success for work it didn't do.

Regression cover for a live incident: with OPENROUTER_API_KEY invisible to the
server (config.py resolved env_file relative to the CWD), four consecutive runs
recorded "11/11 complete" having made zero API calls. AI Citation stayed
"pending" and nothing anywhere said why.
"""
import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from app import services
from app.models import AnalysisRun, PromptExecution, RunStatus
from app.schemas import TopicIn
from app.services.engines.base import EngineClient, RawResponse
from app.services.engines.orchestrator import run_analysis


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def brand(session):
    user, _ = services.register(session, email="a@b.com", password="hunter2pass", org_name="Acme Org")
    b = services.create_owned_brand(
        session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None,
    )
    services.save_topics(session, brand=b, topics=[
        TopicIn(name="Awareness", prompts=["What is Acme and what do they do exactly?"]),
    ])
    return b


def _run(session, brand, total=3) -> AnalysisRun:
    run = AnalysisRun(brand_id=brand.id, status=RunStatus.running, total_prompts=total)
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


class _StubClient(EngineClient):
    """Stands in for OpenRouterClient so no network call is made."""

    def __init__(self, platform="openai", *, error=None, text="Acme is great. https://acme.com"):
        self.platform = platform
        self._error = error
        self._text = text

    def is_configured(self) -> bool:
        return True

    async def ask(self, client, prompt_text: str) -> RawResponse:
        return RawResponse(text="" if self._error else self._text, latency_ms=5, error=self._error)


def test_no_configured_platforms_fails_loudly_instead_of_faking_completion(
    session, brand, monkeypatch,
):
    monkeypatch.setattr("app.services.engines.orchestrator.configured_clients", lambda: [])
    run = _run(session, brand)

    run_analysis(run.id, session)
    session.refresh(run)

    assert run.status == RunStatus.failed
    assert "OPENROUTER_API_KEY" in run.error
    # The old bug: completed_prompts was set to total_prompts, so the UI showed 100%.
    assert run.completed_prompts == 0
    assert session.exec(select(PromptExecution)).all() == []


def test_all_calls_failing_fails_the_run_rather_than_scoring_zero(
    session, brand, monkeypatch,
):
    """An all-error run carries no signal. Completing it would hand scoring.py a
    0% mention rate and wrongly tank the GEO score instead of staying pending."""
    monkeypatch.setattr(
        "app.services.engines.orchestrator.configured_clients",
        lambda: [_StubClient("openai", error="402 insufficient credits")],
    )
    run = _run(session, brand, total=1)

    run_analysis(run.id, session)
    session.refresh(run)

    assert run.status == RunStatus.failed
    assert "402 insufficient credits" in run.error
    # Rows are still persisted for debugging, they just don't count as a result.
    assert len(session.exec(select(PromptExecution)).all()) == 1


def test_partial_failure_still_completes(session, brand, monkeypatch):
    """One flaky platform must not sink an otherwise good run."""
    monkeypatch.setattr(
        "app.services.engines.orchestrator.configured_clients",
        lambda: [_StubClient("openai"), _StubClient("gemini", error="timeout")],
    )
    run = _run(session, brand, total=2)

    run_analysis(run.id, session)
    session.refresh(run)

    assert run.status == RunStatus.completed
    assert run.completed_prompts == 2
    rows = session.exec(select(PromptExecution)).all()
    assert {r.platform: r.status for r in rows} == {"openai": "mentioned", "gemini": "error"}


def test_brand_with_no_active_prompts_completes_with_zero_not_fake_total(
    session, brand, monkeypatch,
):
    monkeypatch.setattr(
        "app.services.engines.orchestrator.configured_clients", lambda: [_StubClient()],
    )
    services.save_topics(session, brand=brand, topics=[])   # archives every prompt
    run = _run(session, brand, total=11)

    run_analysis(run.id, session)
    session.refresh(run)

    assert run.status == RunStatus.completed
    assert run.error is None
    # Must not echo total_prompts back as though 11 calls had happened.
    assert (run.total_prompts, run.completed_prompts) == (0, 0)
