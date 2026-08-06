"""
api/geo_audit.py
================
GEO Audit HTTP endpoints (crawler phase).

Endpoints:
  POST  /api/v1/geo-audit/run            trigger a new crawl
  GET   /api/v1/geo-audit/{run_id}/pages return all crawled pages (for verification)
  GET   /api/v1/geo-audit/latest         latest run for a brand
"""
import json

from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from app.deps import CurrentOrg, SessionDep, get_owned_brand
from app.envelope import envelope
from app.services import geo_audit as svc
from app.services.citability import citability_dict

router = APIRouter(prefix="/api/v1/geo-audit", tags=["geo-audit"])


# ── Request / Response schemas ──────────────────────────────────────────────

class AuditRunIn(BaseModel):
    brandId: str


class RunOut(BaseModel):
    runId: str
    status: str
    crawlStatus: str
    estimatedSeconds: int
    totalSteps: int
    completedSteps: int
    # Set when the brand had active prompts, so this trigger also queued an AI
    # Visibility run -- the frontend polls this as a second, later-starting
    # phase (see trigger_audit_crawl's docstring for why it's combined).
    analysisRunId: str | None = None


class CrawledPageOut(BaseModel):
    id: str
    url: str
    finalUrl: str
    pageType: str
    statusCode: int
    loadTimeMs: int
    isHttps: bool
    title: str
    metaDesc: str
    wordCount: int
    h1Count: int
    h2Count: int
    hasAuthor: bool
    hasDate: bool
    hasStatistics: bool
    hasExtLinks: bool
    hasSchemaOrg: bool
    schemaTypes: list[str]
    canonicalUrl: str | None
    rawText: str
    error: str | None
    citability: dict


def _run_out(run, analysis_run=None) -> dict:
    analysis_run_id = analysis_run.id if analysis_run is not None else getattr(run, "analysis_run_id", None)
    return RunOut(
        runId=run.id,
        status=run.status.value if hasattr(run.status, "value") else run.status,
        crawlStatus=run.crawl_status,
        estimatedSeconds=run.estimated_seconds,
        totalSteps=run.total_steps,
        completedSteps=run.completed_steps,
        analysisRunId=analysis_run_id,
    ).model_dump()


def _page_out(page) -> dict:
    return CrawledPageOut(
        id=page.id,
        url=page.url,
        finalUrl=page.final_url,
        pageType=page.page_type,
        statusCode=page.status_code,
        loadTimeMs=page.load_time_ms,
        isHttps=page.is_https,
        title=page.title or "",
        metaDesc=page.meta_desc or "",
        wordCount=page.word_count,
        h1Count=page.h1_count,
        h2Count=page.h2_count,
        hasAuthor=page.has_author,
        hasDate=page.has_date,
        hasStatistics=page.has_statistics,
        hasExtLinks=page.has_ext_links,
        hasSchemaOrg=page.has_schema_org,
        schemaTypes=json.loads(page.schema_types or "[]"),
        canonicalUrl=page.canonical_url,
        rawText=page.raw_text or "",
        error=page.error,
        citability=citability_dict(page),
    ).model_dump()


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/run")
def trigger_run(
    body: AuditRunIn,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    org: CurrentOrg,
):
    """Trigger a new GEO Audit -- crawl + authority refresh + (if the brand has
    active prompts) an AI Visibility run, all from one click. Returns immediately."""
    brand = get_owned_brand(session, org.id, body.brandId)
    run, analysis_run = svc.trigger_audit_crawl(
        session, org=org, brand=brand, background_tasks=background_tasks
    )
    return envelope(_run_out(run, analysis_run))


@router.get("/latest")
def latest_run(brandId: str, session: SessionDep, org: CurrentOrg):
    """Return the most recent audit run for a brand."""
    run = svc.get_latest_audit_run(session, brandId, org.id)
    if run is None:
        return envelope(None)
    return envelope(_run_out(run))


@router.get("/history")
def audit_history(brandId: str, session: SessionDep, org: CurrentOrg):
    """PRD § History Tab: score-over-time across every completed run."""
    return envelope(svc.get_audit_history(session, brandId, org.id))


@router.get("/{run_id}/pages")
def get_pages(run_id: str, session: SessionDep, org: CurrentOrg):
    """Return all crawled pages for a run. Used to verify crawler output."""
    pages = svc.get_crawl_pages(session, run_id, org.id)
    return envelope([_page_out(p) for p in pages])


@router.get("/{run_id}/score")
def get_score(run_id: str, session: SessionDep, org: CurrentOrg):
    """Return the computed GEO scorecard (dimensions, findings, actions) for a run."""
    _, card = svc.build_scorecard_for_run(session, run_id, org.id)
    return envelope(card.to_dict())


@router.get("/{run_id}/tasks")
def get_tasks(run_id: str, session: SessionDep, org: CurrentOrg, team: str | None = None):
    """Action Plan tab: stats bar, Start Here, team-grouped tasks. team filters
    to one of "eng" | "content_team"; omitted returns every team's group."""
    return envelope(svc.get_action_plan(session, run_id, org.id, team=team))


class TaskStatusIn(BaseModel):
    status: str
    runId: str  # task ids are only unique within a run -- see set_action_task_status


@router.patch("/tasks/{task_id}")
def patch_task_status(task_id: str, body: TaskStatusIn, session: SessionDep, org: CurrentOrg):
    return envelope(svc.set_action_task_status(session, task_id, body.runId, org.id, body.status))


@router.get("/{run_id}/report")
def get_report(run_id: str, session: SessionDep, org: CurrentOrg):
    """Supplementary report: duplicate-content clusters + generated fix artifacts."""
    return envelope(svc.get_audit_report(session, run_id, org.id))
