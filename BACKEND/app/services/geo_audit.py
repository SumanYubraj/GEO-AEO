"""
services/geo_audit.py
=====================
Business logic for GEO Audit runs.
- trigger_audit_crawl : creates the run record(s) + kicks off crawl, authority
                        refresh, AND an AI Visibility analysis run as one
                        combined action (see its docstring for why)
- get_crawl_pages     : returns all CrawledPage records for a run
- get_audit_run       : single run lookup with tenancy guard
"""
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.envelope import AppError
from app.models import AnalysisRun, Brand, CrawledPage, GeoAuditRun, Organization, RunSignals, RunStatus
from app.services import _check_and_use_quota, list_competitors, start_analysis_run
from app.services.crawl.crawler import run_crawl
from app.services.util import clean_domain


def trigger_audit_crawl(
    session: Session,
    *,
    org: Organization,
    brand: Brand,
    background_tasks,          # FastAPI BackgroundTasks instance
    bundle_analysis: bool = True,
) -> tuple[GeoAuditRun, AnalysisRun | None]:
    """
    Create a GeoAuditRun record and queue the site crawl, an authority
    refresh, AND an AI Visibility analysis run, all as background tasks.
    Returns immediately so the API can respond with both run ids.

    This is the single "Re-run Audit" trigger for the whole product -- GEO
    Audit's AI Citation dimension reads from the brand's most recent
    completed AnalysisRun (see api/geo_audit.py's get_score), so a "re-run"
    that only re-crawled the site would leave that 25%-weighted dimension
    silently stale. Bundling all three here means one click keeps every
    number current, and it's why the standalone "Re-run Analysis" button was
    removed from the Visibility page.

    Charges exactly ONE quota unit for the combined action (not one per
    sub-task) -- from the user's perspective this is one "run", matching the
    "{X}/30 analysis runs" framing.

    Background tasks execute in the order queued, not concurrently (FastAPI's
    BackgroundTasks awaits each in turn) -- so the AI analysis genuinely starts
    only after the crawl + authority refresh finish. For a brand with many
    prompts this can push combined wall-clock time past the PRD's "audit
    re-run < 60s" target; see AuditRun.analysisRunId in the frontend for how
    that's surfaced as a second, later-starting progress phase rather than
    hidden.
    """
    _check_and_use_quota(session, org)

    # Estimate: 1 second per page × MAX_PAGES + a few seconds buffer
    estimated = 25  # seconds — conservative estimate shown in the progress bar

    run = GeoAuditRun(
        brand_id=brand.id,
        domain=brand.domain,
        status=RunStatus.running,
        crawl_status="pending",
        total_steps=20,         # matches MAX_PAGES in crawler.py
        completed_steps=0,
        estimated_seconds=estimated,
    )
    session.add(run)
    brand.onboarded = True
    session.add(brand)
    session.commit()
    session.refresh(run)

    # Pass run_id + domain into the background task.
    # We create a NEW session inside the task so it has its own DB connection.
    run_id = run.id
    domain = brand.domain

    def _background_crawl():
        from app.db import get_session
        db_session = next(get_session())
        try:
            run_crawl(run_id, domain, db_session)
        finally:
            db_session.close()

    background_tasks.add_task(_background_crawl)

    # AI Visibility -- quota already charged above, so this uses the
    # quota-free entry point rather than trigger_analysis. None (no prompts
    # configured yet) is expected and fine: run_analysis's own "no active
    # prompts" path completes harmlessly if this were called, but skipping
    # the call entirely when there's nothing to run avoids creating an empty
    # AnalysisRun row the frontend would have to explain.
    #
    # bundle_analysis=False is used by the setup wizard's /setup/first-run,
    # which already offers "Run AI Visibility" and "Run GEO Audit" as
    # independent toggles and triggers analysis itself when checked --
    # bundling here too would silently double-run it (and double the API
    # spend) whenever a new user leaves both checked, which is the default.
    from app.services.engines.orchestrator import active_prompts
    analysis_run = None
    if bundle_analysis and active_prompts(session, brand.id):
        analysis_run = start_analysis_run(session, brand=brand, background_tasks=background_tasks)
        run.analysis_run_id = analysis_run.id
        session.add(run)
        session.commit()
        session.refresh(run)

    # Brand Authority, queued LAST on purpose. The keyless citation proxy reads
    # the most recent COMPLETED AnalysisRun, so running it before the analysis
    # above would score this audit against the PREVIOUS run's citations --
    # leaving authority permanently one run behind. Starlette executes
    # background tasks in queued order, so putting it here means it sees the
    # fresh answers. (Open PageRank doesn't care: it queries a live link graph.)
    authority_domains = [clean_domain(domain)] + [
        clean_domain(c.domain) for c in list_competitors(session, brand.id)
    ]
    brand_id = brand.id

    def _background_authority():
        from app.db import get_session
        from app.services.authority import refresh_authority_sync
        db_session = next(get_session())
        try:
            refresh_authority_sync(db_session, authority_domains, brand_id)
        finally:
            db_session.close()

    background_tasks.add_task(_background_authority)

    return run, analysis_run


def get_audit_run(session: Session, run_id: str, org_id: str) -> GeoAuditRun:
    """Load a GeoAuditRun and verify it belongs to the caller's org."""
    run = session.get(GeoAuditRun, run_id)
    if run is None:
        raise AppError(404, "NOT_FOUND", "Audit run not found")
    brand = session.get(Brand, run.brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Audit run not found")
    return run


def get_crawl_pages(session: Session, run_id: str, org_id: str) -> list[CrawledPage]:
    """Return all CrawledPage records for a run (with tenancy check)."""
    get_audit_run(session, run_id, org_id)   # raises 404 if not found / wrong org
    pages = session.exec(
        select(CrawledPage)
        .where(CrawledPage.run_id == run_id)
        .order_by(CrawledPage.crawled_at)
    ).all()
    return list(pages)


def get_latest_audit_run(session: Session, brand_id: str, org_id: str) -> GeoAuditRun | None:
    """Return the most recent GeoAuditRun for a brand."""
    brand = session.get(Brand, brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Brand not found")
    run = session.exec(
        select(GeoAuditRun)
        .where(GeoAuditRun.brand_id == brand_id)
        .order_by(GeoAuditRun.triggered_at.desc())
    ).first()
    return run


def get_run_signals(session: Session, run_id: str) -> RunSignals | None:
    """Return the run-level RunSignals row (robots/llms/sitemap), or None."""
    return session.get(RunSignals, run_id)


def get_audit_report(session: Session, run_id: str, org_id: str) -> dict:
    """
    Build the supplementary GEO report sections (duplicate-content clusters +
    generated fix artifacts). Tenancy-checked. Does not touch the scorecard.
    """
    from app.services.artifacts import build_artifacts
    from app.services.duplicates import duplicates_dict

    run = get_audit_run(session, run_id, org_id)   # raises 404 if not found / wrong org
    brand = session.get(Brand, run.brand_id)
    pages = session.exec(
        select(CrawledPage).where(CrawledPage.run_id == run_id)
    ).all()
    signals = session.get(RunSignals, run_id)

    return {
        "duplicates": duplicates_dict(pages),
        "artifacts": build_artifacts(
            brand_name=brand.name if brand else run.domain,
            domain=run.domain,
            pages=pages,
            signals=signals,
        ),
    }


def build_scorecard_for_run(session: Session, run_id: str, org_id: str):
    """Shared by GET /score and GET /tasks -- both need the identical Scorecard
    (dimensions for the former, action_tasks for the latter), computed the
    same way so the two views can never disagree with each other."""
    from app.services import get_latest_completed_executions
    from app.services.authority import get_cached_authority
    from app.services.scoring import build_scorecard

    run = get_audit_run(session, run_id, org_id)   # tenancy-checked (raises 404)
    pages = get_crawl_pages(session, run_id, org_id)
    signals = get_run_signals(session, run_id)
    ai_executions = get_latest_completed_executions(session, run.brand_id) or None
    authority = get_cached_authority(session, clean_domain(run.domain))
    return run, build_scorecard(pages, signals, ai_executions=ai_executions,
                                brand_authority=authority, run_id=run_id)


def get_action_plan(session: Session, run_id: str, org_id: str, *, team: str | None = None) -> dict:
    """PRD § Action Plan tab: stats bar, team groups (each with a completion
    %), and a "Start Here" top-3 by score_gain/effort_hours ratio. Task status
    comes from ActionTaskStatus; a task with no row yet defaults to "to_do"."""
    from app.models import ActionTaskStatus

    _, card = build_scorecard_for_run(session, run_id, org_id)
    tasks = card.action_tasks

    stored = {
        row.id: row.status
        for row in session.exec(select(ActionTaskStatus).where(ActionTaskStatus.run_id == run_id)).all()
    }
    for t in tasks:
        t.status = stored.get(t.id, "to_do")

    if team:
        tasks = [t for t in tasks if t.team == team]

    open_tasks = [t for t in tasks if t.status != "done"]
    done_tasks = [t for t in tasks if t.status == "done"]
    total_effort = sum(t.effort_hours for t in open_tasks)
    potential_gain = sum(t.score_gain for t in open_tasks)

    all_teams = sorted({t.team for t in card.action_tasks})
    team_counts = {tm: sum(1 for t in card.action_tasks if t.team == tm) for tm in all_teams}

    groups = []
    for tm in all_teams if not team else [team]:
        team_tasks = [t for t in tasks if t.team == tm]
        if not team_tasks:
            continue
        done_in_team = sum(1 for t in team_tasks if t.status == "done")
        groups.append({
            "team": tm,
            "completionPercent": round(100 * done_in_team / len(team_tasks)) if team_tasks else 0,
            "tasks": [_task_out(t) for t in team_tasks],
        })

    # Start Here: top 3 OPEN tasks by score_gain/effort ratio (PRD's exact rule).
    start_here = sorted(open_tasks, key=lambda t: -(t.score_gain / t.effort_hours))[:3]

    return {
        "runId": run_id,
        "openTasks": len(open_tasks),
        "totalEffortHours": round(total_effort, 1),
        "potentialScoreGain": potential_gain,
        "projectedScore": min(100, card.overall + potential_gain),
        "doneTasks": len(done_tasks),
        "totalTasks": len(tasks),
        "teamCounts": team_counts,
        "startHere": [_task_out(t) for t in start_here],
        "groups": groups,
    }


def _task_out(t) -> dict:
    return {
        "id": t.id, "title": t.title, "detail": t.detail, "dimension": t.dimension,
        "priority": t.priority, "effortHours": t.effort_hours, "scoreGain": t.score_gain,
        "team": t.team, "status": t.status,
        "affectedUrls": t.affected_urls, "affectedPlatforms": t.affected_platforms,
    }


def get_audit_history(session: Session, brand_id: str, org_id: str) -> dict:
    """PRD § History Tab: one row per completed run, delta vs. the previous
    run, and each row's full 6-dimension breakdown for the expanded state.

    Caveat, and why: ai_citation / brand_authority are read fresh (current
    AnalysisRun / authority cache) for every historical row rather than
    snapshotted at that run's own time, because neither was ever stored
    per-run. The other 4 dimensions ARE exactly that run's own crawl data.
    So a past run's ai_citation/brand_authority score reflects "if this crawl
    were scored today," not "what it actually scored back then" -- close
    enough to show a trend, not exact enough to promise as an audit trail.
    """
    brand = session.get(Brand, brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Brand not found")

    runs = list(session.exec(
        select(GeoAuditRun)
        .where(GeoAuditRun.brand_id == brand_id, GeoAuditRun.status == RunStatus.completed)
        .order_by(GeoAuditRun.triggered_at.asc())
    ).all())

    from app.services.scoring import GRADE_ARC_COLOR

    rows = []
    previous_score: float | None = None
    for run in runs:
        _, card = build_scorecard_for_run(session, run.id, org_id)
        rows.append({
            "runId": run.id,
            "triggeredAt": run.triggered_at.isoformat(),
            "overallScore": card.overall,
            "grade": card.grade,
            "gradeColor": GRADE_ARC_COLOR.get(card.grade, "#64748B"),
            "delta": round(card.overall - previous_score) if previous_score is not None else None,
            "dimensions": [
                {"key": d.key, "label": d.label, "score": d.score, "status": d.status, "severity": d.severity}
                for d in card.dimensions
            ],
        })
        previous_score = card.overall

    rows.reverse()  # newest first, per the PRD's "Latest" badge sitting on top
    if rows:
        rows[0]["isLatest"] = True
    for r in rows[1:]:
        r["isLatest"] = False

    return {"brandId": brand_id, "rows": rows}


def set_action_task_status(session: Session, task_id: str, run_id: str, org_id: str, status: str) -> dict:
    """PATCH /geo-audit/tasks/:taskId. run_id is required alongside task_id
    because task ids aren't globally unique on their own scope (they're a hash
    of run_id + dimension + title) -- this also doubles as the tenancy check,
    since get_audit_run raises 404 for a run the caller's org doesn't own."""
    from app.models import ActionTaskStatus

    get_audit_run(session, run_id, org_id)  # raises 404 if wrong org / not found
    if status not in ("to_do", "in_progress", "done"):
        raise AppError(422, "INVALID_STATUS", "status must be one of to_do, in_progress, done", field="status")

    row = session.get(ActionTaskStatus, task_id)
    if row is None:
        row = ActionTaskStatus(id=task_id, run_id=run_id, status=status)
    else:
        row.status = status
        row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()
    return {"id": task_id, "status": row.status}
