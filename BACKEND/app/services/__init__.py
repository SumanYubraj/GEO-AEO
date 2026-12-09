"""Business logic for auth + the setup flow. No FastAPI imports here."""
import math
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.config import settings
from app.envelope import AppError
from app.models import (
    AnalysisRun,
    Brand,
    BrandCompetitor,
    GeoAuditRun,
    Organization,
    Prompt,
    PromptExecution,
    RunStatus,
    Topic,
    User,
)
from app.security import create_access_token, hash_password, verify_password
from app.services.util import clean_domain as _clean_domain

# Topic/Prompt.status vocabulary. "archived" was added here (not as a new
# column) because SQLite's create_all can add tables but never columns to an
# existing table -- see RunSignals' docstring in models.py for the same
# constraint applied to GeoAuditRun.
ACTIVE = "active"
PAUSED = "paused"
ARCHIVED = "archived"

# ---------------------------------------------------------------- auth


def register(session: Session, *, email: str, password: str, org_name: str) -> tuple[User, str]:
    allowed_domains = settings.allowed_signup_domains_list
    if allowed_domains:
        domain = email.rsplit("@", 1)[-1].lower() if "@" in email else ""
        if domain not in allowed_domains:
            raise AppError(
                403,
                "SIGNUP_NOT_ALLOWED",
                "Sign-up is restricted to approved email domains",
                field="email",
            )
    existing = session.exec(select(User).where(User.email == email)).first()
    if existing:
        raise AppError(409, "EMAIL_TAKEN", "An account with this email already exists", field="email")
    org = Organization(name=org_name, monthly_runs_limit=settings.MONTHLY_RUNS_LIMIT)
    session.add(org)
    session.flush()
    user = User(org_id=org.id, email=email, password_hash=hash_password(password))
    session.add(user)
    session.commit()
    session.refresh(user)
    token = create_access_token(user_id=user.id, org_id=org.id)
    return user, token


def login(session: Session, *, email: str, password: str) -> tuple[User, str]:
    user = session.exec(select(User).where(User.email == email)).first()
    if user is None or not verify_password(password, user.password_hash):
        raise AppError(401, "BAD_CREDENTIALS", "Incorrect email or password")
    token = create_access_token(user_id=user.id, org_id=user.org_id)
    return user, token


def owned_brands(session: Session, org_id: str) -> list[Brand]:
    return list(
        session.exec(
            select(Brand).where(Brand.org_id == org_id, Brand.is_owner == True)  # noqa: E712
        ).all()
    )


def setup_complete(session: Session, org_id: str) -> bool:
    return any(b.onboarded for b in owned_brands(session, org_id))


# ---------------------------------------------------------------- brand / competitors


def create_owned_brand(session: Session, *, org_id: str, name: str, domain: str,
                       logo_url: str | None) -> Brand:
    brand = Brand(org_id=org_id, name=name, domain=_clean_domain(domain),
                  logo_url=logo_url, is_owner=True)
    session.add(brand)
    session.commit()
    session.refresh(brand)
    return brand


def add_competitor(session: Session, *, org_id: str, owned_brand: Brand, name: str,
                   domain: str) -> Brand:
    """Re-links an existing unlinked competitor Brand with the same cleaned
    domain (in the same org) instead of creating a new row, if one exists.
    Without this, unlink_competitor's remove-then-re-add cycle would fork a
    competitor's history across two Brand rows every time -- this makes
    remove-then-re-add *restore* history instead."""
    domain = _clean_domain(domain)
    existing = session.exec(
        select(Brand).where(
            Brand.org_id == org_id, Brand.domain == domain, Brand.is_owner == False,  # noqa: E712
        )
    ).first()
    if existing is not None:
        existing.name = name
        session.add(existing)
        competitor = existing
    else:
        competitor = Brand(org_id=org_id, name=name, domain=domain, is_owner=False)
        session.add(competitor)
        session.flush()

    link = session.get(BrandCompetitor, (owned_brand.id, competitor.id))
    if link is None:
        session.add(BrandCompetitor(owned_brand_id=owned_brand.id, competitor_brand_id=competitor.id))
    session.commit()
    session.refresh(competitor)
    return competitor


def list_competitors(session: Session, owned_brand_id: str) -> list[Brand]:
    links = session.exec(
        select(BrandCompetitor).where(BrandCompetitor.owned_brand_id == owned_brand_id)
    ).all()
    ids = [link.competitor_brand_id for link in links]
    if not ids:
        return []
    return list(session.exec(select(Brand).where(Brand.id.in_(ids))).all())


def update_competitor(session: Session, *, org_id: str, owned_brand_id: str, competitor_id: str,
                      name: str | None = None, domain: str | None = None) -> Brand:
    """Edits a tracked competitor in place, so its BrandCompetitor link and
    history survive the change -- unlike remove-then-re-add, which forks the
    row whenever the domain is what's being corrected.

    Renaming affects FUTURE runs only: mentioned_brands rows are captured by
    name at parse time, so past executions keep the name they were matched on.
    """
    link = session.get(BrandCompetitor, (owned_brand_id, competitor_id))
    competitor = session.get(Brand, competitor_id)
    if link is None or competitor is None or competitor.org_id != org_id or competitor.is_owner:
        raise AppError(404, "NOT_FOUND", "Competitor not found")

    if domain is not None:
        cleaned = _clean_domain(domain)
        if cleaned != competitor.domain:
            clash = session.exec(
                select(Brand).where(
                    Brand.org_id == org_id,
                    Brand.domain == cleaned,
                    Brand.id != competitor_id,
                )
            ).first()
            if clash is not None:
                raise AppError(
                    409, "DOMAIN_TAKEN",
                    "Another brand in this workspace already uses that domain",
                    field="domain",
                )
            competitor.domain = cleaned

    if name is not None:
        competitor.name = name

    session.add(competitor)
    session.commit()
    session.refresh(competitor)
    return competitor


def unlink_competitor(session: Session, *, owned_brand_id: str, competitor_id: str) -> None:
    """Removes the BrandCompetitor link only -- the competitor Brand row is
    kept. share_of_voice/competitors_overview build their tracked set from
    the CURRENT link set, so an unlinked competitor drops out of future
    tracking while its historical mentioned_brands entries stay intact (they
    were captured by name at parse time, not by a foreign key to this row)."""
    link = session.get(BrandCompetitor, (owned_brand_id, competitor_id))
    if link is None:
        raise AppError(404, "NOT_FOUND", "Competitor not found")
    session.delete(link)
    session.commit()


# ---------------------------------------------------------------- topics / prompts


def save_topics(session: Session, *, brand: Brand, topics: list) -> list[Topic]:
    """Non-destructive upsert -- see schemas.py's TopicIn/PromptIn for the
    id-preserving request shape. NEVER deletes a row: an omitted topic or
    prompt is archived, not removed, so PromptExecution history (which has a
    hard FK to prompt_id, unenforced by SQLite) is never orphaned.

    Re-submitting an archived id reactivates it -- that doubles as the
    Restore affordance, for free.
    """
    existing_topics: dict[str, Topic] = {
        t.id: t for t in session.exec(select(Topic).where(Topic.brand_id == brand.id)).all()
    }
    existing_prompts: dict[str, Prompt] = {}
    if existing_topics:
        existing_prompts = {
            p.id: p for p in session.exec(
                select(Prompt).where(Prompt.topic_id.in_(existing_topics.keys()))
            ).all()
        }

    # Phase 1 -- validate everything before mutating anything (never half-write).
    seen_topic_ids: set[str] = set()
    seen_prompt_ids: set[str] = set()
    for i, t in enumerate(topics):
        if not t.name.strip():
            raise AppError(422, "INVALID_TOPIC", "Topic name is required", field=f"topics.{i}.name")
        if t.id is not None:
            if t.id not in existing_topics:
                raise AppError(404, "NOT_FOUND", "Topic not found", field=f"topics.{i}.id")
            if t.id in seen_topic_ids:
                raise AppError(422, "DUPLICATE_ID", "Duplicate topic id in request", field=f"topics.{i}.id")
            seen_topic_ids.add(t.id)
        for j, p in enumerate(t.prompts):
            # PromptIn.text already enforces 10-500 chars on the raw string
            # (schemas.py); stripping can only shrink it, so the only gap left
            # to catch here is whitespace-padded text that's empty once trimmed.
            if len(p.text.strip()) < 10:
                raise AppError(
                    422, "INVALID_PROMPT", "Prompt text must be at least 10 non-whitespace characters",
                    field=f"topics.{i}.prompts.{j}.text",
                )
            if p.id is not None:
                if p.id not in existing_prompts:
                    raise AppError(404, "NOT_FOUND", "Prompt not found", field=f"topics.{i}.prompts.{j}.id")
                if p.id in seen_prompt_ids:
                    raise AppError(
                        422, "DUPLICATE_ID", "Duplicate prompt id in request",
                        field=f"topics.{i}.prompts.{j}.id",
                    )
                seen_prompt_ids.add(p.id)

    # Phase 2 -- mutate. id present -> update in place (preserves id/created_at);
    # id absent -> insert. Prompts may move between the brand's own topics.
    kept_topic_ids: set[str] = set()
    kept_prompt_ids: set[str] = set()
    saved: list[Topic] = []

    for t in topics:
        name = t.name.strip()
        if t.id is not None:
            topic = existing_topics[t.id]
            topic.name = name
            topic.status = ACTIVE
            session.add(topic)
        else:
            topic = Topic(brand_id=brand.id, name=name)
            session.add(topic)
            session.flush()
        kept_topic_ids.add(topic.id)

        for p in t.prompts:
            text = p.text.strip()[:500]
            if p.id is not None:
                prompt = existing_prompts[p.id]
                prompt.text = text
                prompt.status = ACTIVE
                prompt.topic_id = topic.id
                session.add(prompt)
            else:
                prompt = Prompt(topic_id=topic.id, text=text)
                session.add(prompt)
                session.flush()
            kept_prompt_ids.add(prompt.id)

        saved.append(topic)

    # Phase 3 -- archive whatever the payload omitted (never delete).
    for topic_id, topic in existing_topics.items():
        if topic_id not in kept_topic_ids:
            topic.status = ARCHIVED
            session.add(topic)
    for prompt_id, prompt in existing_prompts.items():
        if prompt_id not in kept_prompt_ids:
            prompt.status = ARCHIVED
            session.add(prompt)

    session.commit()
    return saved


def get_topics_with_prompts(
    session: Session, brand_id: str, *, include_archived: bool = False,
) -> list[tuple[Topic, list[Prompt]]]:
    topic_query = select(Topic).where(Topic.brand_id == brand_id)
    if not include_archived:
        topic_query = topic_query.where(Topic.status != ARCHIVED)
    topics = session.exec(topic_query).all()

    out = []
    for t in topics:
        prompt_query = select(Prompt).where(Prompt.topic_id == t.id)
        if not include_archived:
            prompt_query = prompt_query.where(Prompt.status != ARCHIVED)
        prompts = session.exec(prompt_query).all()
        out.append((t, list(prompts)))
    return out


# suggest_topics moved to services/topic_suggester.py. The version that lived
# here templated the brand name into all 11 prompts, which made AI Citation
# score a structural 100% -- see topic_suggester's module docstring.


# ---------------------------------------------------------------- runs


def _check_and_use_quota(session: Session, org: Organization) -> None:
    if org.monthly_runs_used >= org.monthly_runs_limit:
        raise AppError(
            429, "QUOTA_EXCEEDED", "Monthly run quota exhausted",
            extra={"remainingRuns": 0, "resetAt": _month_reset().isoformat()},
        )
    org.monthly_runs_used += 1
    session.add(org)


def start_analysis_run(session: Session, *, brand: Brand, background_tasks) -> AnalysisRun:
    """Create an AnalysisRun record and queue the real AI Prompt Executor as a
    background task. Does NOT check/consume quota -- callers decide that (see
    trigger_analysis below for the standalone case, and
    services/geo_audit.py's trigger_audit_crawl for the combined-run case,
    which charges one quota unit for crawl + authority + this together)."""
    from app.services.engines import configured_clients
    from app.services.engines.orchestrator import active_prompts, run_analysis

    prompts = active_prompts(session, brand.id)
    n_clients = max(len(configured_clients()), 1)
    total = min(max(len(prompts), 1) * n_clients, settings.MAX_EXECUTIONS_PER_RUN)
    estimated = max(15, math.ceil(total / settings.ANALYSIS_MAX_CONCURRENCY) * 3)

    run = AnalysisRun(brand_id=brand.id, status=RunStatus.running,
                      total_prompts=total, estimated_seconds=estimated)
    session.add(run)
    brand.onboarded = True
    session.add(brand)
    session.commit()
    session.refresh(run)

    run_id = run.id

    def _background_analysis():
        from app.db import get_session
        db_session = next(get_session())
        try:
            run_analysis(run_id, db_session)
        finally:
            db_session.close()

    background_tasks.add_task(_background_analysis)
    return run


def trigger_analysis(session: Session, *, org: Organization, brand: Brand, background_tasks) -> AnalysisRun:
    """Standalone AI Visibility trigger -- charges its own quota unit. Kept for
    API completeness (e.g. scripts, a future dedicated re-run) even though the
    Visibility page's own "Re-run" button was removed in favour of GEO Audit's
    single combined trigger (see services/geo_audit.py's trigger_audit_crawl)."""
    _check_and_use_quota(session, org)
    return start_analysis_run(session, brand=brand, background_tasks=background_tasks)


def get_run_status(session: Session, run_id: str, org_id: str) -> dict:
    run = session.get(AnalysisRun, run_id)
    kind = "analysis"
    if run is None:
        run = session.get(GeoAuditRun, run_id)
        kind = "audit"
    if run is None:
        raise AppError(404, "NOT_FOUND", "Run not found")

    brand = session.get(Brand, run.brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Run not found")

    return _run_status_dict(run, kind)


def get_latest_analysis_status(session: Session, brand_id: str, org_id: str) -> dict | None:
    """Most recent AnalysisRun for a brand (regardless of status), in the same
    shape as get_run_status -- mirrors services/geo_audit.py's
    get_latest_audit_run so the frontend can restore an in-progress run's
    poll target after a page reload."""
    brand = session.get(Brand, brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Brand not found")
    run = session.exec(
        select(AnalysisRun)
        .where(AnalysisRun.brand_id == brand_id)
        .order_by(AnalysisRun.triggered_at.desc())
    ).first()
    return _run_status_dict(run, "analysis") if run is not None else None


def get_latest_completed_executions(session: Session, brand_id: str) -> list[PromptExecution]:
    """PromptExecution rows for the brand's most recent completed AnalysisRun,
    or [] if Module A hasn't run yet -- feeds scoring.build_scorecard's
    ai_citation dimension (see api/geo_audit.py's get_score)."""
    run = session.exec(
        select(AnalysisRun)
        .where(AnalysisRun.brand_id == brand_id, AnalysisRun.status == RunStatus.completed)
        .order_by(AnalysisRun.completed_at.desc())
    ).first()
    if run is None:
        return []
    return list(session.exec(
        select(PromptExecution).where(PromptExecution.run_id == run.id)
    ).all())


def _run_status_dict(run, kind: str) -> dict:
    # Both run kinds now just read a real progress counter -- analysis used to
    # fake this via elapsed-wall-clock math before the AI Prompt Executor existed.
    total = max(run.total_prompts if kind == "analysis" else run.total_steps, 1)
    completed = (run.completed_prompts if kind == "analysis" else run.completed_steps) or 0
    percent = min(100, int(completed / total * 100))
    if run.status == RunStatus.completed:
        percent, completed = 100, total

    return {"run_id": run.id, "kind": kind, "status": run.status.value,
            "completed": completed, "total": total, "percent": percent,
            # Only AnalysisRun carries a reason today; audit runs have no error column.
            "error": getattr(run, "error", None)}


# ---------------------------------------------------------------- helpers


def _month_reset() -> datetime:
    now = datetime.now(timezone.utc)
    year = now.year + (1 if now.month == 12 else 0)
    month = 1 if now.month == 12 else now.month + 1
    return datetime(year, month, 1, tzinfo=timezone.utc)
