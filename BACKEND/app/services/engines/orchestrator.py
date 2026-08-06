"""
services/engines/orchestrator.py
=================================
Module A's AI Prompt Executor -- the real implementation behind AnalysisRun.

Entry point `run_analysis(run_id, session)` is called from a FastAPI
BackgroundTask (see services/__init__.py's trigger_analysis), the same pattern
services/crawl/crawler.py's run_crawl uses for GEO Audit. Unlike the crawler
this module fans out to 3 external AI-platform APIs, so it runs its own
asyncio event loop internally while the rest of the app stays fully sync.

Partial-failure tolerance: EngineClient.ask() never raises, so one platform
failing never aborts the run -- it's just recorded as a PromptExecution with
status="error".
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone

import httpx
from sqlalchemy import func
from sqlmodel import Session, select

from app.config import settings
from app.models import AnalysisRun, Brand, CitationVerdict, Prompt, PromptExecution, RunStatus
from app.services import get_topics_with_prompts, list_competitors
from app.services.citation_judge import judge_mention
from app.services.company_profile import get_company_profile
from app.services.engines import EngineClient, configured_clients
from app.services.parser import mentions_name, parse_response
from app.services.sentiment import classify_sentiment
from app.services.util import clean_domain

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 30.0


def active_prompts(session: Session, brand_id: str) -> list[Prompt]:
    """Prompts belonging to active topics, filtered to active prompts.
    Reuses get_topics_with_prompts (services/__init__.py) rather than
    re-querying Topic/Prompt directly.

    Archived topics/prompts are excluded twice over: get_topics_with_prompts'
    default (include_archived=False) already drops them, and the explicit
    "active" checks below additionally exclude "paused". Either filter alone
    would be correct; keeping both makes the exclusion obvious at the call
    site that actually spends money (every prompt here becomes N platform
    calls)."""
    prompts: list[Prompt] = []
    for topic, topic_prompts in get_topics_with_prompts(session, brand_id):
        if topic.status != "active":
            continue
        prompts += [p for p in topic_prompts if p.status == "active"]
    return prompts


def _fail(session: Session, run: AnalysisRun, reason: str) -> None:
    """Mark a run failed with a user-facing reason (surfaced by /runs/{id}/status)."""
    logger.error("run_analysis %s failed: %s", run.id, reason)
    run.status = RunStatus.failed
    run.error = reason
    run.completed_at = datetime.now(timezone.utc)
    session.add(run)
    session.commit()


def run_analysis(run_id: str, session: Session) -> None:
    """Sync entry point -- called inside a FastAPI BackgroundTask."""
    run = session.get(AnalysisRun, run_id)
    if run is None:
        logger.error("run_analysis: AnalysisRun %s not found", run_id)
        return
    try:
        asyncio.run(_run_analysis_async(run_id, session))
    except Exception:
        logger.exception("Analysis failed for run %s", run_id)
        run = session.get(AnalysisRun, run_id)
        if run is not None:
            run.status = RunStatus.failed
            session.add(run)
            session.commit()
        raise


async def _run_analysis_async(run_id: str, session: Session) -> None:
    run = session.get(AnalysisRun, run_id)
    brand = session.get(Brand, run.brand_id)

    prompts = active_prompts(session, brand.id)
    clients = configured_clients()

    if not clients:
        # A missing OPENROUTER_API_KEY is a deployment fault, not an empty result.
        # Reporting it as a completed run is what previously let four runs show
        # "11/11 complete" having made zero API calls, leaving AI Citation stuck
        # on "pending" with nothing anywhere explaining why.
        _fail(session, run, "No AI platforms configured -- set OPENROUTER_API_KEY in BACKEND/.env and restart the server.")
        return

    if not prompts:
        # Genuinely nothing to do. Complete honestly with zero counters rather
        # than echoing total_prompts back as though work had happened.
        logger.info("run_analysis %s: brand %s has no active prompts", run_id, brand.id)
        run.status = RunStatus.completed
        run.total_prompts = 0
        run.completed_prompts = 0
        run.completed_at = datetime.now(timezone.utc)
        session.add(run)
        session.commit()
        return

    owned_domain = clean_domain(brand.domain)
    competitors = list_competitors(session, brand.id)
    competitor_names = [c.name for c in competitors]
    competitor_domains = [clean_domain(c.domain) for c in competitors]
    # Read once per run, not once per execution -- fetched here so a missing
    # profile (never built yet) just means "no judging this run", not a
    # per-pair lookup cost. None is the expected, non-error state until a
    # brand's profile has been generated at least once.
    company_profile = get_company_profile(session, brand.id) if settings.CITATION_JUDGE_ENABLED else None

    pairs = [(p, c) for p in prompts for c in clients]
    if len(pairs) > settings.MAX_EXECUTIONS_PER_RUN:
        # Hard cap so a brand with many topics/prompts can't trigger unbounded LLM spend.
        logger.warning(
            "run_analysis %s: capping %d prompt×platform pairs to %d",
            run_id, len(pairs), settings.MAX_EXECUTIONS_PER_RUN,
        )
        pairs = pairs[: settings.MAX_EXECUTIONS_PER_RUN]

    sem = asyncio.Semaphore(settings.ANALYSIS_MAX_CONCURRENCY)
    lock = asyncio.Lock()  # guards session writes -- SQLModel's Session isn't concurrency-safe

    async def _one(prompt: Prompt, client: EngineClient, http_client: httpx.AsyncClient) -> None:
        async with sem:
            resp = await client.ask(http_client, prompt.text)
        parsed = parse_response(
            resp,
            brand_name=brand.name,
            owned_domain=owned_domain,
            competitor_names=competitor_names,
            competitor_domains=competitor_domains,
        )
        sentiment = None
        if not resp.error:
            # Isolated from parse_response on purpose -- the core mention/citation
            # path never depends on the Beta flag or on OPENROUTER_API_KEY being set.
            sentiment = await classify_sentiment(
                http_client, brand_name=brand.name, response_text=resp.text,
            )
        verdict = None
        if company_profile is not None and parsed.status == "mentioned":
            # Only for rows the cheap regex already flagged -- cost scales
            # with mention rate, not with prompt count. Isolated exactly like
            # sentiment above: the flag/profile absence path never blocks or
            # alters the core mention/citation result.
            verdict = await judge_mention(
                http_client, brand_name=brand.name, company_summary=company_profile.summary,
                prompt_text=prompt.text, response_text=resp.text,
            )
        async with lock:
            execution = PromptExecution(
                run_id=run_id,
                prompt_id=prompt.id,
                platform=client.platform,
                status=parsed.status,
                sentiment=sentiment,
                prompt_branded=mentions_name(prompt.text, brand.name),
                # Combined so downstream aggregation (services/visibility.py)
                # can compute share-of-voice across every tracked entity, not
                # just the owned brand -- `status` still reflects the owned
                # brand's own mention outcome for the scoring dimension.
                mentioned_brands=json.dumps(parsed.mentioned_brands + parsed.mentioned_competitors),
                cited_urls=json.dumps([asdict(c) for c in parsed.cited_urls]),
                raw_response=resp.text[:8000],
                error=resp.error,
                latency_ms=resp.latency_ms,
            )
            session.add(execution)
            if verdict is not None:
                # execution.id is populated at construction (default_factory),
                # so it's available before the row is ever flushed.
                session.add(CitationVerdict(
                    execution_id=execution.id, on_topic=verdict.on_topic,
                    confidence=verdict.confidence, reasoning=verdict.reasoning,
                    model=verdict.model,
                ))
            run.completed_prompts += 1
            session.add(run)
            session.commit()

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as http_client:
        # gather (not TaskGroup) -- ask() never raises, so one bad response never
        # cancels the rest; only a genuine DB/programming error should surface.
        await asyncio.gather(*(_one(p, c, http_client) for p, c in pairs))

    # Partial failure is fine and expected (one flaky platform shouldn't sink a
    # run), but if *every* call failed there is no signal at all -- completing
    # would hand scoring.py an all-error set, which reads as 0% mention rate and
    # would wrongly tank the GEO score instead of staying "pending".
    errored = session.exec(
        select(func.count()).select_from(PromptExecution)
        .where(PromptExecution.run_id == run_id, PromptExecution.error.is_not(None))
    ).one()
    if errored == len(pairs):
        first = session.exec(
            select(PromptExecution.error)
            .where(PromptExecution.run_id == run_id, PromptExecution.error.is_not(None))
        ).first()
        _fail(session, run, f"All {len(pairs)} AI platform calls failed. First error: {first}")
        return

    run.status = RunStatus.completed
    run.completed_at = datetime.now(timezone.utc)
    session.add(run)
    session.commit()
