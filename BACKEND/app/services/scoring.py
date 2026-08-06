"""
services/scoring.py
===================
Pure-function GEO Audit scoring engine.

Turns the raw signals the crawler collects (CrawledPage rows + run-level
RunSignals) into the business-facing scorecard a company owner can act on:

  * 6 weighted dimensions — 4 computed from the crawl, 2 pending other modules
  * an overall GEO-readiness score (renormalised over the dimensions we can
    actually measure) + a letter grade F–A
  * findings — what's strong / what's lacking, with affected-page counts
  * a prioritised "start here" action list

No DB or network here: everything is derived from the objects passed in, so the
engine is fully unit-testable.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

# Dimension weights (PRD § GEO Audit). Must sum to 100.
WEIGHTS = {
    "ai_citation": 25,
    "brand_authority": 20,
    "content_credibility": 20,
    "ai_platform_presence": 15,
    "structured_data": 10,
    "technical_health": 10,
}

LABELS = {
    "ai_citation": "AI Citation",
    "brand_authority": "Brand Authority",
    "content_credibility": "Content Credibility",
    "ai_platform_presence": "AI Platform Presence",
    "structured_data": "Structured Data",
    "technical_health": "Technical Health",
}

# Dimensions we cannot compute from a site crawl alone (need other modules).
PENDING_REASON = {
    "ai_citation": "Needs the AI Prompt Executor (Module A) — measures whether AI engines actually cite you.",
    "brand_authority": "Needs an external backlink / domain-authority source (e.g. Ahrefs or Moz).",
}

# Module A ran, but every prompt named the brand. Those answers repeat the name
# by construction, so they cannot measure visibility -- scoring them produced a
# guaranteed 100%. See _ai_citation.
NO_UNBRANDED_REASON = (
    "Add prompts that don't mention your brand (e.g. “best CRM for small teams”). "
    "Asking “what is <brand>?” makes the answer repeat your name, which can't measure visibility."
)
NO_UNBRANDED_SUMMARY = "No unbranded prompts yet."

MIN_DEPTH_WORDS = 300
GOOD_LOAD_MS = 800
OK_LOAD_MS = 1500
SLOW_LOAD_MS = 3000

VALUABLE_SCHEMA = {
    "Organization", "WebSite", "WebPage", "Article", "BlogPosting", "NewsArticle",
    "FAQPage", "BreadcrumbList", "Product", "Service", "LocalBusiness", "Person",
}


# PRD § Score Breakdown severity bands, applied to the raw 0-100 dimension
# score (not the weight-adjusted contribution) -- otherwise a 10%-weight
# dimension could mathematically never reach "good".
SEVERITY_GOOD = 70
SEVERITY_FAIR = 40


def _severity_for(score: float) -> str:
    if score >= SEVERITY_GOOD:
        return "good"
    if score >= SEVERITY_FAIR:
        return "fair"
    return "critical"


# PRD § Score Hero Card grade table -- deliberately NOT evenly-spaced bands;
# A/B require a materially higher bar than a naive /20 split would give.
GRADE_BANDS: list[tuple[int, str]] = [
    (95, "A"), (85, "B"), (75, "C"), (60, "D"), (0, "F"),
]
GRADE_ARC_COLOR = {
    "A": "#166534", "B": "#0E7490", "C": "#CA8A04", "D": "#92400E", "F": "#991B1B",
}
GRADE_LABEL = {
    "A": "Excellent", "B": "Good", "C": "Okay", "D": "Fair", "F": "Needs Work",
}


@dataclass
class Dimension:
    key: str
    label: str
    weight: int
    status: str             # "scored" | "pending"
    score: int | None
    summary: str
    pending_reason: str | None = None
    # good (>=70) | fair (40-69) | critical (<40) on the raw score -- None
    # while pending, since there's nothing to band yet (PRD § Score Breakdown).
    severity: str | None = None


@dataclass
class Finding:
    severity: str           # "high" | "medium" | "low" | "good"
    dimension: str
    title: str
    detail: str
    affected: int = 0
    fix: str = ""           # imperative version, used to seed the action list
    # Clickable URLs for the Action Plan / Details tabs' "Where" field. Only
    # populated for page-level findings (content_credibility, structured_data,
    # technical_health iterate real CrawledPage rows); run-level dimensions
    # (ai_platform_presence, ai_citation, brand_authority) have no single page
    # to point at, so this stays empty there rather than a fabricated URL.
    affected_urls: list[str] = field(default_factory=list)


@dataclass
class Action:
    priority: int
    title: str
    detail: str
    dimension: str


# PRD § Action Plan: which team owns a fix. A simple per-dimension default --
# technical/config dimensions go to eng, content/positioning ones to
# content_team. Not per-finding because the PRD's own example ("eng 8,
# content_team 4") is also a coarse split, not a per-task assignment rule.
TEAM_FOR_DIMENSION = {
    "structured_data": "eng",
    "technical_health": "eng",
    "ai_platform_presence": "eng",
    "content_credibility": "content_team",
    "ai_citation": "content_team",
    "brand_authority": "content_team",
}

# Effort estimate by severity, in hours -- a rough placeholder (the PRD
# doesn't specify a formula) so the Action Plan's stats bar has something
# concrete to sum, clearly labelled as an estimate in the UI.
EFFORT_HOURS = {"high": 6, "medium": 3, "low": 1}
SCORE_GAIN_FACTOR = {"high": 0.35, "medium": 0.18, "low": 0.06}


@dataclass
class ActionTask:
    id: str                 # stable within one run: hash(run_id, dimension, title)
    title: str
    detail: str
    dimension: str
    priority: str            # "HIGH" | "MEDIUM" | "LOW" -- from the finding's severity
    effort_hours: float
    score_gain: int          # estimated overall-score points if fixed (see SCORE_GAIN_FACTOR)
    team: str                 # "eng" | "content_team"
    status: str = "to_do"     # to_do | in_progress | done -- filled in by the API layer
    affected_urls: list[str] = field(default_factory=list)
    affected_platforms: list[str] = field(default_factory=list)


@dataclass
class Scorecard:
    overall: int
    grade: str
    scored_weight: int
    pages_total: int
    pages_ok: int
    dimensions: list[Dimension] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    actions: list[Action] = field(default_factory=list)
    # PRD § Score Hero Card additions -- all default to "nothing to show yet"
    # so the n==0 early-return path (no crawled pages) stays valid without
    # having to restate every field.
    things_to_fix: int = 0
    platform_readiness: list[dict] = field(default_factory=list)
    lagging_dimensions: list[str] = field(default_factory=list)   # PRD "Where You're Lagging" -- exactly 3 keys
    narrative: str = ""
    next_grade: str | None = None
    points_to_next: int = 0
    grade_progress_pct: float = 0.0
    action_tasks: list[ActionTask] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Emit camelCase JSON to match the frontend convention."""
        return {
            "overall": self.overall,
            "grade": self.grade,
            "gradeLabel": GRADE_LABEL.get(self.grade, self.grade),
            "gradeColor": GRADE_ARC_COLOR.get(self.grade, "#64748B"),
            "scoredWeight": self.scored_weight,
            "pagesTotal": self.pages_total,
            "pagesOk": self.pages_ok,
            "thingsToFix": self.things_to_fix,
            "narrative": self.narrative,
            "nextGrade": self.next_grade,
            "pointsToNext": self.points_to_next,
            "gradeProgress": self.grade_progress_pct,
            "laggingDimensions": self.lagging_dimensions,
            "platformReadiness": self.platform_readiness,
            "dimensions": [
                {
                    "key": d.key, "label": d.label, "weight": d.weight,
                    "status": d.status, "score": d.score, "summary": d.summary,
                    "pendingReason": d.pending_reason, "severity": d.severity,
                }
                for d in self.dimensions
            ],
            "findings": [
                {
                    "severity": f.severity, "dimension": f.dimension,
                    "title": f.title, "detail": f.detail, "affected": f.affected,
                    "affectedUrls": f.affected_urls,
                }
                for f in self.findings
            ],
            "actions": [
                {"priority": a.priority, "title": a.title, "detail": a.detail,
                 "dimension": a.dimension}
                for a in self.actions
            ],
            "actionTasks": [
                {
                    "id": t.id, "title": t.title, "detail": t.detail, "dimension": t.dimension,
                    "priority": t.priority, "effortHours": t.effort_hours, "scoreGain": t.score_gain,
                    "team": t.team, "status": t.status,
                    "affectedUrls": t.affected_urls, "affectedPlatforms": t.affected_platforms,
                }
                for t in self.action_tasks
            ],
        }


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _frac(count: int, total: int) -> float:
    return (count / total) if total else 0.0


def grade_for(score: float) -> str:
    for floor, grade in GRADE_BANDS:
        if score >= floor:
            return grade
    return "F"  # unreachable (0 is always >= the last band's floor) -- for mypy/completeness


def grade_progress(score: float, grade: str) -> dict:
    """Points needed to reach the next grade up, and how far into the current
    band the score already is (0-1) -- powers the Score Hero Card's "progress
    to next grade" bar. Already-A returns next_grade=None. Keys are snake_case
    to unpack directly into Scorecard's fields; to_dict() camelCases them."""
    idx = next(i for i, (_, g) in enumerate(GRADE_BANDS) if g == grade)
    floor = GRADE_BANDS[idx][0]
    if idx == 0:
        return {"next_grade": None, "points_to_next": 0, "grade_progress_pct": 1.0}
    ceiling = GRADE_BANDS[idx - 1][0]
    band_width = ceiling - floor
    return {
        "next_grade": GRADE_BANDS[idx - 1][1],
        "points_to_next": max(0, ceiling - round(score)),
        "grade_progress_pct": round((score - floor) / band_width, 3) if band_width else 1.0,
    }


# --------------------------------------------------------------------------
# Dimension scorers — each returns (score 0-100, summary, [findings])
# --------------------------------------------------------------------------

MAX_AFFECTED_URLS = 10  # cap so a large site's findings don't ship huge payloads


def _urls(pages: list, cap: int = MAX_AFFECTED_URLS) -> list[str]:
    return [p.url for p in pages[:cap]]


def _content_credibility(ok) -> tuple[float, str, list[Finding]]:
    n = len(ok)
    author = sum(1 for p in ok if p.has_author)
    stats = sum(1 for p in ok if p.has_statistics)
    dates = sum(1 for p in ok if p.has_date)
    ext = sum(1 for p in ok if p.has_ext_links)
    deep = sum(1 for p in ok if p.word_count >= MIN_DEPTH_WORDS)

    score = 100 * (
        0.25 * _frac(author, n)
        + 0.30 * _frac(stats, n)
        + 0.15 * _frac(dates, n)
        + 0.15 * _frac(ext, n)
        + 0.15 * _frac(deep, n)
    )
    summary = f"Author {author}/{n} · statistics {stats}/{n} · dates {dates}/{n} · depth {deep}/{n}"

    findings: list[Finding] = []
    if n - stats > 0:
        findings.append(Finding(
            "medium", "content_credibility",
            f"{n - stats} page(s) cite no statistics or evidence",
            "AI engines preferentially cite pages with concrete data. Add figures, "
            "study references, or “according to” claims.",
            n - stats,
            f"Add statistics or cited evidence to {n - stats} page(s)",
            affected_urls=_urls([p for p in ok if not p.has_statistics])))
    if n - author > 0:
        findings.append(Finding(
            "medium", "content_credibility",
            f"{n - author} page(s) have no visible author",
            "Named authorship (a byline, or Person/Article schema) is a credibility "
            "signal AI engines weigh heavily.",
            n - author,
            f"Add a named author / byline to {n - author} page(s)",
            affected_urls=_urls([p for p in ok if not p.has_author])))
    if n - deep > 0:
        findings.append(Finding(
            "low", "content_credibility",
            f"{n - deep} page(s) are thin (< {MIN_DEPTH_WORDS} words)",
            "Very short pages give AI engines little substance to extract and cite.",
            n - deep,
            f"Expand {n - deep} thin page(s) past {MIN_DEPTH_WORDS} words",
            affected_urls=_urls([p for p in ok if p.word_count < MIN_DEPTH_WORDS])))
    if stats == n and author == n and n > 0:
        findings.append(Finding(
            "good", "content_credibility",
            "Every page has authorship and evidence",
            "Strong credibility signals across the whole site.", n))
    return score, summary, findings


def _structured_data(ok) -> tuple[float, str, list[Finding]]:
    n = len(ok)
    schema = sum(1 for p in ok if p.has_schema_org)
    types: set[str] = set()
    for p in ok:
        try:
            types |= set(json.loads(p.schema_types or "[]"))
        except (json.JSONDecodeError, TypeError):
            pass
    valuable_found = VALUABLE_SCHEMA & types
    richness = min(len(valuable_found) / 4, 1.0)

    score = 100 * (0.75 * _frac(schema, n) + 0.25 * richness)
    summary = f"Schema on {schema}/{n} pages · {len(valuable_found)} key type(s)"

    findings: list[Finding] = []
    if n - schema > 0:
        findings.append(Finding(
            "high", "structured_data",
            f"{n - schema} page(s) have no Schema.org markup",
            "JSON-LD lets AI engines parse who you are and what you offer. Without it "
            "they have to guess.",
            n - schema,
            f"Add JSON-LD (Organization / Service / Article) to {n - schema} page(s)",
            affected_urls=_urls([p for p in ok if not p.has_schema_org])))
    elif schema == n and n > 0:
        findings.append(Finding(
            "good", "structured_data",
            "Schema.org markup on every page",
            f"Found {len(valuable_found)} valuable types — AI engines can parse your site cleanly.", n))
    return score, summary, findings


def _technical_health(ok) -> tuple[float, str, list[Finding]]:
    n = len(ok)
    https = sum(1 for p in ok if p.is_https)
    canon = sum(1 for p in ok if p.canonical_url)
    h1ok = sum(1 for p in ok if p.h1_count == 1)
    avg_load = round(sum(p.load_time_ms for p in ok) / n) if n else 0

    if avg_load <= GOOD_LOAD_MS:
        speed = 1.0
    elif avg_load <= OK_LOAD_MS:
        speed = 0.7
    elif avg_load <= SLOW_LOAD_MS:
        speed = 0.4
    else:
        speed = 0.15

    score = 100 * (
        0.35 * _frac(https, n)
        + 0.25 * speed
        + 0.20 * _frac(canon, n)
        + 0.20 * _frac(h1ok, n)
    )
    summary = f"HTTPS {https}/{n} · avg {avg_load}ms · canonical {canon}/{n} · single-H1 {h1ok}/{n}"

    findings: list[Finding] = []
    if n - https > 0:
        findings.append(Finding(
            "high", "technical_health",
            f"{n - https} page(s) are not served over HTTPS",
            "Non-HTTPS pages are penalised and may be skipped by AI crawlers.",
            n - https, f"Serve {n - https} page(s) over HTTPS",
            affected_urls=_urls([p for p in ok if not p.is_https])))
    if avg_load > OK_LOAD_MS:
        findings.append(Finding(
            "medium", "technical_health",
            f"Slow average load time ({avg_load}ms)",
            "Slow pages get crawled less often and less completely.",
            n, "Improve page load time (target < 800ms)",
            affected_urls=_urls(sorted(ok, key=lambda p: -p.load_time_ms))))
    if n - canon > 0:
        findings.append(Finding(
            "low", "technical_health",
            f"{n - canon} page(s) have no canonical URL",
            "Canonical tags prevent duplicate-content confusion for crawlers.",
            n - canon, f"Add a canonical tag to {n - canon} page(s)",
            affected_urls=_urls([p for p in ok if not p.canonical_url])))
    if n - h1ok > 0:
        findings.append(Finding(
            "low", "technical_health",
            f"{n - h1ok} page(s) don't have exactly one H1",
            "A single clear H1 helps AI engines identify the page's main topic.",
            n - h1ok, f"Fix the H1 structure on {n - h1ok} page(s)",
            affected_urls=_urls([p for p in ok if p.h1_count != 1])))
    if https == n and avg_load <= GOOD_LOAD_MS and n > 0:
        findings.append(Finding(
            "good", "technical_health",
            "Fast and fully HTTPS",
            f"All pages HTTPS, average load {avg_load}ms.", n))
    return score, summary, findings


def _ai_platform_presence(sig) -> tuple[float, str, list[Finding]]:
    total = sig.ai_bots_total or 1
    allowed = sig.ai_bots_allowed
    blocked = max(total - allowed, 0)
    bots_frac = _frac(allowed, total)
    llms = 1.0 if sig.has_llms_txt else 0.0
    sitemap = 1.0 if sig.has_sitemap else 0.0

    score = 100 * (0.55 * bots_frac + 0.25 * llms + 0.20 * sitemap)
    summary = (
        f"AI crawlers allowed {allowed}/{total} · "
        f"llms.txt {'yes' if sig.has_llms_txt else 'no'} · "
        f"sitemap {'yes' if sig.has_sitemap else 'no'}"
    )

    findings: list[Finding] = []
    if blocked > 0:
        findings.append(Finding(
            "high", "ai_platform_presence",
            f"{blocked} AI crawler(s) blocked in robots.txt",
            "If you block GPTBot, PerplexityBot, Google-Extended, etc. those engines "
            "can never cite you.",
            blocked, "Allow major AI crawlers in robots.txt"))
    if not sig.has_llms_txt:
        findings.append(Finding(
            "medium", "ai_platform_presence",
            "No /llms.txt published",
            "llms.txt tells AI engines what your site is about and which pages matter "
            "most — an emerging GEO best practice.",
            0, "Publish an /llms.txt file"))
    if not sig.has_sitemap:
        findings.append(Finding(
            "low", "ai_platform_presence",
            "No sitemap.xml found",
            "A sitemap helps crawlers discover all your pages.",
            0, "Publish a sitemap.xml"))
    if blocked == 0 and sig.has_llms_txt and sig.has_sitemap:
        findings.append(Finding(
            "good", "ai_platform_presence",
            "Wide open to AI crawlers",
            "No AI bots blocked, llms.txt and sitemap present.", 0))
    return score, summary, findings


# PRD § Platform Readiness Section -- one row per named AI platform, each with
# its own status + one-line reason, distinct from ai_platform_presence's single
# aggregate score above. Built from the SAME robots_summary the crawler already
# collects (per-bot allowed/blocked/not_found), so no new data collection.
PLATFORM_BOTS = {
    "google_ai_overviews": ["Googlebot", "Google-Extended"],
    "chatgpt": ["GPTBot", "ChatGPT-User"],
    "perplexity": ["PerplexityBot"],
    "gemini": ["Googlebot", "Google-Extended"],
}
PLATFORM_LABELS = {
    "google_ai_overviews": "Google AI Overviews", "chatgpt": "ChatGPT",
    "perplexity": "Perplexity", "gemini": "Gemini",
}


def _bot_status(robots: dict, bots: list[str]) -> str:
    """"blocked" if ANY of a platform's bots is explicitly blocked, else
    "allowed" if all are known-allowed, else "unknown" (not_found -- default
    posture, effectively allowed but unverified)."""
    statuses = [robots.get(b, "not_found") for b in bots]
    if "blocked" in statuses:
        return "blocked"
    if all(s == "allowed" for s in statuses):
        return "allowed"
    return "unknown"


def _platform_readiness(robots: dict, *, has_llms_txt: bool, structured_score: float,
                        content_score: float, authority_score: float | None) -> list[dict]:
    rows = []

    # ChatGPT: PRD -- "Checks llms.txt, schema markup, robots disallow for GPTBot".
    bot = _bot_status(robots, PLATFORM_BOTS["chatgpt"])
    if bot == "blocked":
        status, reason = "blocked", "GPTBot is disallowed in robots.txt -- ChatGPT can't crawl this site at all."
    elif not has_llms_txt:
        status, reason = "partial", "Crawlable, but no /llms.txt to guide what ChatGPT should prioritise."
    elif structured_score < SEVERITY_FAIR:
        status, reason = "not_ready", "Crawlable, but almost no Schema.org markup for it to parse."
    else:
        status, reason = "ready", "Crawlable, llms.txt published, schema markup present."
    rows.append({"platform": "chatgpt", "label": PLATFORM_LABELS["chatgpt"], "status": status, "reason": reason})

    # Perplexity: PRD -- "Checks PerplexityBot robots.txt rules, page crawlability, citation backlinks".
    bot = _bot_status(robots, PLATFORM_BOTS["perplexity"])
    if bot == "blocked":
        status, reason = "blocked", "PerplexityBot is disallowed in robots.txt."
    elif authority_score is None:
        status, reason = "not_ready", "Crawlable, but no domain-authority signal yet to judge citation-worthiness."
    elif authority_score < SEVERITY_FAIR:
        status, reason = "partial", "Crawlable, but domain authority is low -- fewer backlinks for Perplexity to cite."
    else:
        status, reason = "ready", "Crawlable with an established domain authority signal."
    rows.append({"platform": "perplexity", "label": PLATFORM_LABELS["perplexity"], "status": status, "reason": reason})

    # Gemini: PRD -- "Google KG presence, structured data, Google Business Profile
    # signals". No public API for KG/GBP membership, so this approximates with
    # the same Google bot rules + structured data score, and says so.
    bot = _bot_status(robots, PLATFORM_BOTS["gemini"])
    if bot == "blocked":
        status, reason = "blocked", "Googlebot or Google-Extended is disallowed in robots.txt."
    elif structured_score < SEVERITY_FAIR:
        status, reason = "not_ready", "Crawlable, but too little Schema.org markup for Knowledge Graph eligibility."
    elif structured_score < SEVERITY_GOOD:
        status, reason = "partial", "Crawlable with some structured data; Knowledge Graph / Business Profile status not verified."
    else:
        status, reason = "ready", "Crawlable with solid structured data (Knowledge Graph / Business Profile status not directly checked)."
    rows.append({"platform": "gemini", "label": PLATFORM_LABELS["gemini"], "status": status, "reason": reason})

    # Google AI Overviews: PRD -- "Reads structured data, E-E-A-T, robots.txt
    # blocking rules". E-E-A-T is approximated via the content_credibility score.
    bot = _bot_status(robots, PLATFORM_BOTS["google_ai_overviews"])
    if bot == "blocked":
        status, reason = "blocked", "Googlebot or Google-Extended is disallowed in robots.txt."
    elif structured_score < SEVERITY_FAIR:
        status, reason = "not_ready", "Crawlable, but almost no structured data for Overviews to extract."
    elif content_score < SEVERITY_GOOD:
        status, reason = "partial", "Structured data present, but authorship/evidence signals (E-E-A-T) are thin."
    else:
        status, reason = "ready", "Structured data and E-E-A-T signals both present."
    rows.append({"platform": "google_ai_overviews", "label": PLATFORM_LABELS["google_ai_overviews"],
                "status": status, "reason": reason})

    return rows


def _ai_citation(executions: list) -> tuple[float, str, list[Finding]]:
    """executions: PromptExecution rows (app.models) for the brand's most
    recent completed AnalysisRun -- see Module A's AI Prompt Executor.

    Scored on UNBRANDED prompts only. A prompt that names the brand ("What is
    Acme?") forces the answer to repeat it, so counting those mentions scores
    100% by construction and measures nothing. Only a category prompt ("best
    CRM for small teams") lets the engine choose whether to name you -- that
    choice is the actual visibility signal.

    Branded executions are still collected and shown in Module A (positioning,
    sentiment, which sources get cited) -- they just can't drive this score.
    """
    unbranded = [e for e in executions if not e.prompt_branded]
    errored = sum(1 for e in unbranded if e.status == "error")
    valid = len(unbranded) - errored
    mentioned = sum(1 for e in unbranded if e.status == "mentioned")
    competitors_only = sum(1 for e in unbranded if e.status == "competitors_only")

    if valid == 0:
        # Caller renders this as "pending" -- see build_scorecard.
        return None, NO_UNBRANDED_SUMMARY, []

    score = 100 * _frac(mentioned, valid)
    summary = f"Named in {mentioned}/{valid} unbranded AI answers"
    if competitors_only:
        summary += f" · competitors only in {competitors_only}"
    branded_n = len(executions) - len(unbranded)
    if branded_n:
        summary += f" ({branded_n} branded prompt(s) excluded)"

    findings: list[Finding] = []
    rate = mentioned / valid
    if rate < 0.3:
        findings.append(Finding(
            "high", "ai_citation",
            "Rarely named when buyers ask about your category",
            f"Your brand appeared in only {mentioned} of {valid} answers to prompts that "
            "did not mention you by name. That is what a prospect who hasn't heard of "
            "you actually sees.",
            valid - mentioned,
            "Publish comparison / “best X for Y” content, then re-run AI Visibility"))
    elif competitors_only > mentioned:
        findings.append(Finding(
            "medium", "ai_citation",
            "Competitors named more often than you",
            f"{competitors_only} answer(s) named a tracked competitor but not you.",
            competitors_only,
            "Target the prompts where competitors win"))
    elif rate == 1.0:
        findings.append(Finding(
            "good", "ai_citation",
            "Named in every unbranded answer",
            f"All {valid} category prompts surfaced your brand.", valid))
    return score, summary, findings


AUTHORITY_PROVIDER_LABELS = {
    "open_page_rank": "Open PageRank",
    "citation_proxy": "estimated from AI citations",
}


def _brand_authority(result) -> tuple[float, str, list[Finding]]:
    """result: authority.base.AuthorityResult for the brand's own domain.

    Always names its source: a real link-graph rank and a keyless estimate are
    not interchangeable, and the reader deserves to know which one they're
    looking at (see authority/proxy.py).
    """
    score = float(result.score_normalized)
    label = AUTHORITY_PROVIDER_LABELS.get(result.provider, result.provider)
    if result.score_raw is not None:
        summary = f"Domain rank {result.score_raw:.1f}/10 · {label}"
    else:
        summary = f"Authority {round(score)}/100 · {label}"

    findings: list[Finding] = []
    if score < 30:
        findings.append(Finding(
            "medium", "brand_authority",
            "Low domain authority",
            "A low link-graph rank makes AI engines less likely to trust and cite your domain.",
            0, "Invest in earned backlinks / off-site brand mentions"))
    if result.provider == "citation_proxy":
        findings.append(Finding(
            "low", "brand_authority",
            "Brand Authority is an estimate, not measured backlink data",
            "Scored from how many third-party domains AI engines cited, because no "
            "domain-authority provider is configured. Add a free OPEN_PAGE_RANK_API_KEY "
            "for real link-graph data.",
            0, "Add OPEN_PAGE_RANK_API_KEY to BACKEND/.env"))
    return score, summary, findings


# --------------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------------

def _narrative(overall: int, grade: str, scored: list[Dimension],
               lagging: list[Dimension], things_to_fix: int) -> str:
    """Deterministic, template-built summary paragraph (PRD § Score Hero Card
    "AI-generated narrative"). Built from the scorecard's own numbers rather
    than a real LLM call: it's read on every score view (not just after a
    fresh run), so it needs to be instant, free, and identical for identical
    inputs -- an LLM call would add per-view latency/cost and could phrase an
    unchanged score differently between two page loads."""
    if not scored:
        return "No dimensions could be scored yet -- run a GEO Audit to get started."

    best = max(scored, key=lambda d: d.score or 0)
    worst = lagging[0] if lagging else None

    parts = [f"Your GEO readiness score is {overall}/100 ({GRADE_LABEL[grade]})."]
    if best is not worst and best.score is not None:
        parts.append(f"{best.label} is your strongest area at {best.score}/100.")
    if worst is not None and worst.score is not None and worst is not best:
        parts.append(f"{worst.label} is holding you back the most, at {worst.score}/100.")
    if things_to_fix > 0:
        parts.append(f"There {'is' if things_to_fix == 1 else 'are'} {things_to_fix} thing{'s' if things_to_fix != 1 else ''} to fix.")
    else:
        parts.append("No outstanding issues in the dimensions measured so far.")
    return " ".join(parts)


def _pending(key: str, reason: str, summary: str = "Not yet measured.") -> Dimension:
    return Dimension(key, LABELS[key], WEIGHTS[key], "pending", None, summary, reason)


def _build_actions(findings: list[Finding], *, ai_citation_pending: bool) -> list[Action]:
    sev_order = {"high": 0, "medium": 1, "low": 2}
    gaps = sorted(
        (f for f in findings if f.severity in sev_order),
        key=lambda f: (sev_order[f.severity], -WEIGHTS.get(f.dimension, 0)),
    )
    actions: list[Action] = []
    for i, f in enumerate(gaps[:4], start=1):
        actions.append(Action(i, f.fix or f.title, f.detail, f.dimension))
    if ai_citation_pending:
        # Only nudge toward running Module A while it's genuinely still pending --
        # once it's scored, this would be stale advice.
        actions.append(Action(
            len(actions) + 1,
            "Measure your AI citations",
            "Run AI Visibility to see whether ChatGPT, Gemini and Perplexity actually "
            "mention your brand — that's 25% of your GEO score.",
            "ai_citation"))
    return actions


def _build_action_tasks(run_id: str, findings: list[Finding]) -> list[ActionTask]:
    """One ActionTask per non-good finding -- the Action Plan tab's full task
    list (unlike _build_actions above, which caps at ~4 for the old Overview
    "Start here" card). id is a stable hash of (run_id, dimension, title), so
    a task's persisted status (see ActionTaskStatus) survives page reloads of
    the SAME run without a real primary key on Finding itself."""
    sev_to_priority = {"high": "HIGH", "medium": "MEDIUM", "low": "LOW"}
    tasks: list[ActionTask] = []
    for f in findings:
        if f.severity not in sev_to_priority:
            continue
        task_id = hashlib.sha1(f"{run_id}:{f.dimension}:{f.title}".encode()).hexdigest()[:16]
        tasks.append(ActionTask(
            id=task_id,
            title=f.fix or f.title,
            detail=f.detail,
            dimension=f.dimension,
            priority=sev_to_priority[f.severity],
            effort_hours=EFFORT_HOURS[f.severity],
            score_gain=max(1, round(WEIGHTS.get(f.dimension, 10) * SCORE_GAIN_FACTOR[f.severity])),
            team=TEAM_FOR_DIMENSION.get(f.dimension, "eng"),
            affected_urls=f.affected_urls,
        ))
    return tasks


def build_scorecard(pages, signals=None, *,
                     ai_executions: list | None = None,
                     brand_authority=None,
                     run_id: str = "") -> Scorecard:
    """Build the full scorecard from crawled pages (+ optional run signals).

    ai_executions / brand_authority are optional -- brands that haven't run
    Module A yet (or whose domain hasn't had an authority lookup) still see
    those two dimensions as "pending", exactly as before Module A existed.
    This function stays DB/network-free; callers (api/geo_audit.py) fetch the
    data and pass it in.
    """
    ok = [p for p in pages if not p.error and p.status_code == 200]
    n = len(ok)

    if n == 0:
        dims = [_pending(k, "No successfully crawled pages.", "No data.") for k in WEIGHTS]
        return Scorecard(overall=0, grade="F", scored_weight=0,
                         pages_total=len(pages), pages_ok=0, dimensions=dims)

    dims: list[Dimension] = []
    findings: list[Finding] = []

    cc_score, cc_sum, cc_find = _content_credibility(ok)
    sd_score, sd_sum, sd_find = _structured_data(ok)
    th_score, th_sum, th_find = _technical_health(ok)
    dims.append(Dimension("content_credibility", LABELS["content_credibility"], 20, "scored",
                          round(cc_score), cc_sum, severity=_severity_for(cc_score)))
    dims.append(Dimension("structured_data", LABELS["structured_data"], 10, "scored",
                          round(sd_score), sd_sum, severity=_severity_for(sd_score)))
    dims.append(Dimension("technical_health", LABELS["technical_health"], 10, "scored",
                          round(th_score), th_sum, severity=_severity_for(th_score)))
    findings += cc_find + sd_find + th_find

    if signals is not None:
        ap_score, ap_sum, ap_find = _ai_platform_presence(signals)
        dims.append(Dimension("ai_platform_presence", LABELS["ai_platform_presence"], 15, "scored",
                              round(ap_score), ap_sum, severity=_severity_for(ap_score)))
        findings += ap_find
    else:
        dims.append(_pending(
            "ai_platform_presence",
            "Re-run the audit to collect robots.txt / llms.txt / sitemap signals.",
            "Not collected on this run."))

    # Two distinct reasons ai_citation can be unscorable: Module A never ran, or
    # it ran but every prompt named the brand (so nothing measures visibility).
    # _ai_citation returns None for the second case and explains it in the summary.
    ac_score: float | None = None
    if ai_executions is not None:
        ac_score, ac_sum, ac_find = _ai_citation(ai_executions)
        if ac_score is not None:
            dims.append(Dimension("ai_citation", LABELS["ai_citation"], 25, "scored",
                                  round(ac_score), ac_sum, severity=_severity_for(ac_score)))
            findings += ac_find
        else:
            dims.append(_pending("ai_citation", NO_UNBRANDED_REASON, ac_sum))
    else:
        dims.append(_pending("ai_citation", PENDING_REASON["ai_citation"]))
    ai_citation_pending = ac_score is None

    authority_score: float | None = None
    if brand_authority is not None and brand_authority.score_normalized is not None:
        authority_score = brand_authority.score_normalized
        ba_score, ba_sum, ba_find = _brand_authority(brand_authority)
        dims.append(Dimension("brand_authority", LABELS["brand_authority"], 20, "scored",
                              round(ba_score), ba_sum, severity=_severity_for(ba_score)))
        findings += ba_find
    else:
        dims.append(_pending("brand_authority", PENDING_REASON["brand_authority"]))

    scored = [d for d in dims if d.status == "scored"]
    scored_weight = sum(d.weight for d in scored)
    overall = round(sum(d.score * d.weight for d in scored) / scored_weight) if scored_weight else 0
    grade = grade_for(overall)

    dims.sort(key=lambda d: (-d.weight, d.label))
    sev_order = {"high": 0, "medium": 1, "low": 2, "good": 3}
    findings.sort(key=lambda f: (sev_order.get(f.severity, 9), -WEIGHTS.get(f.dimension, 0)))

    platform_readiness = _platform_readiness(
        json.loads(signals.robots_summary or "{}") if signals is not None else {},
        has_llms_txt=signals.has_llms_txt if signals is not None else False,
        structured_score=sd_score, content_score=cc_score, authority_score=authority_score,
    )

    things_to_fix = sum(1 for f in findings if f.severity != "good")
    lagging = sorted(scored, key=lambda d: d.score or 0)[:3]

    return Scorecard(
        overall=overall, grade=grade, scored_weight=scored_weight,
        pages_total=len(pages), pages_ok=n,
        dimensions=dims, findings=findings,
        actions=_build_actions(findings, ai_citation_pending=ai_citation_pending),
        things_to_fix=things_to_fix,
        platform_readiness=platform_readiness,
        lagging_dimensions=[d.key for d in lagging],
        narrative=_narrative(overall, grade, scored, lagging, things_to_fix),
        action_tasks=_build_action_tasks(run_id, findings),
        **grade_progress(overall, grade),
    )
