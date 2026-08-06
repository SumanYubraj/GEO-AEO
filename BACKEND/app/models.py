"""SQLModel tables (multi-tenant). Subset needed for the auth + setup flow.

Aligns with DOCUMENTS/GEO-AEO-Platform-Technical-Build-Spec.md §4.
Later phases extend PromptExecution, DimensionScore, Finding, ActionTask, etc.
"""
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlmodel import Field, SQLModel


def _id() -> str:
    return uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class AIPlatform(str, Enum):
    openai = "openai"
    gemini = "gemini"
    google_ai = "google_ai"
    perplexity = "perplexity"


class RunStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class Organization(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    name: str
    monthly_runs_limit: int = 30
    monthly_runs_used: int = 0
    created_at: datetime = Field(default_factory=_now)


class User(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    org_id: str = Field(foreign_key="organization.id", index=True)
    email: str = Field(index=True, unique=True)
    password_hash: str
    created_at: datetime = Field(default_factory=_now)


class Brand(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    org_id: str = Field(foreign_key="organization.id", index=True)
    name: str
    domain: str
    logo_url: str | None = None
    is_owner: bool = False           # owned (switchable) brand vs tracked competitor
    onboarded: bool = False          # first-run triggered → setup complete for this brand
    created_at: datetime = Field(default_factory=_now)


class BrandCompetitor(SQLModel, table=True):
    owned_brand_id: str = Field(foreign_key="brand.id", primary_key=True)
    competitor_brand_id: str = Field(foreign_key="brand.id", primary_key=True)


class Topic(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    brand_id: str = Field(foreign_key="brand.id", index=True)
    name: str
    status: str = "active"           # active | paused


class Prompt(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    topic_id: str = Field(foreign_key="topic.id", index=True)
    text: str
    status: str = "active"           # active | paused
    created_at: datetime = Field(default_factory=_now)


class AnalysisRun(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    brand_id: str = Field(foreign_key="brand.id", index=True)
    status: RunStatus = RunStatus.queued
    total_prompts: int = 0
    completed_prompts: int = 0
    estimated_seconds: int = 0
    triggered_at: datetime = Field(default_factory=_now)
    completed_at: datetime | None = None
    # Why a run failed, surfaced to the UI. Added after launch, so db.py's
    # _add_missing_columns() backfills it on existing SQLite databases.
    error: str | None = None


class GeoAuditRun(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    brand_id: str = Field(foreign_key="brand.id", index=True)
    domain: str
    status: RunStatus = RunStatus.queued
    total_steps: int = 0
    completed_steps: int = 0
    estimated_seconds: int = 0
    overall_score: float | None = None
    grade: str | None = None
    triggered_at: datetime = Field(default_factory=_now)
    completed_at: datetime | None = None
    # crawler fields
    crawl_status: str = "pending"   # pending | crawling | done | failed
    total_pages_crawled: int = 0
    # Paired AnalysisRun queued by the same "Re-run Audit" click (see
    # services/geo_audit.py's trigger_audit_crawl) -- None if the brand had no
    # active prompts at trigger time. Lets a page reload mid-run resume
    # polling both phases instead of losing track of the second one.
    analysis_run_id: str | None = None


class PageType(str, Enum):
    homepage = "homepage"
    about = "about"
    blog = "blog"
    pricing = "pricing"
    contact = "contact"
    service = "service"
    general = "general"


class CrawledPage(SQLModel, table=True):
    id: str = Field(default_factory=_id, primary_key=True)
    run_id: str = Field(foreign_key="geoauditrun.id", index=True)
    url: str
    final_url: str
    page_type: str = PageType.general
    status_code: int = 0
    load_time_ms: int = 0
    is_https: bool = False
    title: str = ""
    meta_desc: str = ""
    word_count: int = 0
    h1_count: int = 0
    h2_count: int = 0
    has_author: bool = False
    has_date: bool = False
    has_statistics: bool = False
    has_ext_links: bool = False
    has_schema_org: bool = False
    schema_types: str = "[]"        # JSON list of @type strings found
    canonical_url: str | None = None
    raw_text: str = ""              # first 3000 chars of body text
    error: str | None = None        # fetch error message if any
    crawled_at: datetime = Field(default_factory=_now)


class RunSignals(SQLModel, table=True):
    """Run-level (not per-page) signals: robots.txt AI-bot rules, llms.txt, sitemap.

    Stored in its own table so adding it doesn't require altering geoauditrun
    (SQLite create_all can add new tables but not new columns).
    """
    run_id: str = Field(foreign_key="geoauditrun.id", primary_key=True)
    robots_found: bool = False
    robots_summary: str = "{}"      # JSON {bot: allowed|blocked|not_found}
    ai_bots_allowed: int = 0        # bots not explicitly blocked (default-allow)
    ai_bots_total: int = 0
    has_llms_txt: bool = False
    has_sitemap: bool = False
    collected_at: datetime = Field(default_factory=_now)


class PromptExecution(SQLModel, table=True):
    """One (prompt x AI platform) call made by the Module A AI Prompt Executor.

    cited_urls is JSON text (list of {url, domain, type, citation_category,
    is_primary_mention}) rather than a child table -- same convention as
    CrawledPage.schema_types.
    """
    id: str = Field(default_factory=_id, primary_key=True)
    run_id: str = Field(foreign_key="analysisrun.id", index=True)
    prompt_id: str = Field(foreign_key="prompt.id", index=True)
    platform: str                      # AIPlatform value: openai | gemini | perplexity
    status: str                        # mentioned | competitors_only | not_mentioned | error
    # Did the prompt itself name the brand? Asking "what is Acme?" guarantees the
    # answer says "Acme", so those responses cannot measure visibility -- only
    # unbranded prompts can. Snapshotted per execution because a brand can be
    # renamed later, which would silently re-classify history. See scoring._ai_citation.
    prompt_branded: bool = False
    sentiment: str | None = None       # positive | neutral | negative | None (Beta-gated)
    mentioned_brands: str = "[]"       # JSON list[str]
    cited_urls: str = "[]"             # JSON list[dict] -- see docstring
    raw_response: str = ""             # truncated to ~8000 chars
    error: str | None = None           # populated when status == "error"
    latency_ms: int = 0
    executed_at: datetime = Field(default_factory=_now)


class BrandAuthorityCache(SQLModel, table=True):
    """Domain-authority lookup cache, keyed on domain (not brand_id) -- DA barely
    changes and competitor domains are shared across orgs, so one row serves everyone.
    """
    domain: str = Field(primary_key=True)
    provider: str = "none"              # "open_page_rank" | "none"
    score_raw: float | None = None      # provider's native scale (Open PageRank: 0-10)
    score_normalized: int | None = None # 0-100, what scoring.py consumes
    fetched_at: datetime = Field(default_factory=_now)
    stale: bool = False                 # True if a refetch failed but we kept the last good value


class CitedPageCache(SQLModel, table=True):
    """Body text of a page an AI engine cited, fetched once and kept.

    Backs the Brand Authority proxy's verification step: before a cited domain
    counts as third-party recognition, we confirm the page genuinely names the
    brand (see services/authority/verification.py). Without this, unrelated
    namesakes -- aurigaspa.com, aurtech.com -- scored as authority evidence.

    Keyed on url (not domain): one domain can host both a real article about
    the brand and a dozen unrelated pages, and only the former is evidence.

    Text is stored rather than a per-brand boolean so adding a competitor later
    re-scans existing rows for free instead of re-fetching every page.
    """
    url: str = Field(primary_key=True)
    domain: str = Field(index=True)
    status: str = "ok"                   # ok | failed
    text: str = ""                       # extracted body text, capped by AUTHORITY_PAGE_TEXT_CAP
    error: str | None = None
    fetched_at: datetime = Field(default_factory=_now)


class CompanyProfile(SQLModel, table=True):
    """One-paragraph summary of what an owned brand actually does, generated once
    from its own website (see services/company_profile.py) and reused as grounding
    context for the citation judge below -- NOT for writing the brand's tracked
    prompts, which stay user-authored (Topics & Prompts editor)."""
    brand_id: str = Field(foreign_key="brand.id", primary_key=True)
    summary: str
    source_urls: str = "[]"             # JSON list[str] -- pages the summary was built from
    is_fallback: bool = False           # True if the site couldn't be crawled and this
                                         # is the name/domain-only guess (see infer_category)
    generated_at: datetime = Field(default_factory=_now)


class ActionTaskStatus(SQLModel, table=True):
    """Persisted status for one Action Plan task (PRD § Action Plan: "To do
    button cycles To do -> In progress -> Done, persists via PATCH"). Tasks
    themselves are computed fresh from the scorecard's findings every time
    (see scoring.py's ActionTask / _build_action_tasks) -- this table only
    stores the one thing that can't be recomputed: what the user did about it.

    id is deterministic (hash of run_id + dimension + title, computed in
    scoring.py), so re-fetching the same run's action plan always resolves
    back to the same status row without a separate lookup table."""
    id: str = Field(primary_key=True)
    run_id: str = Field(foreign_key="geoauditrun.id", index=True)
    status: str = "to_do"    # to_do | in_progress | done
    updated_at: datetime = Field(default_factory=_now)


class CitationVerdict(SQLModel, table=True):
    """LLM judge's read on ONE PromptExecution already flagged status="mentioned"
    by the cheap regex match in parser.py (see services/citation_judge.py).

    A separate table, not columns on PromptExecution, so this stays purely
    additive: the raw name-match status is never overwritten, and scoring.py
    does not read on_topic yet -- see CITATION_JUDGE_ENABLED's docstring in
    config.py for why (needs a human-labelled accuracy eval first, same gate
    sentiment.py went through)."""
    id: str = Field(default_factory=_id, primary_key=True)
    execution_id: str = Field(foreign_key="promptexecution.id", index=True, unique=True)
    on_topic: bool                      # genuinely about THIS company, not a namesake/dismissive mention
    confidence: float                   # 0-1, the judge's own stated confidence
    reasoning: str                      # one sentence, for human review during the eval pass
    model: str                          # OpenRouter model slug that produced this verdict
    created_at: datetime = Field(default_factory=_now)
