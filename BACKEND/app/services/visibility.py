"""
services/visibility.py
=======================
Module A read-side aggregations over PromptExecution rows, accumulated across
every AnalysisRun a brand has ever triggered (retriggers never delete old
rows -- see services/engines/orchestrator.py). Backs api/visibility.py.
"""
from __future__ import annotations

import json
import logging
import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlmodel import Session, select

from app.envelope import AppError
from app.models import AnalysisRun, Brand, Prompt, PromptExecution, Topic
from app.services import ACTIVE, ARCHIVED, PAUSED, get_topics_with_prompts, list_competitors
from app.services.parser import mentions_name

logger = logging.getLogger(__name__)


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _period_cutoff(days: int | None) -> datetime | None:
    if not days:
        return None
    return datetime.now(timezone.utc) - timedelta(days=days)


def _brand_or_404(session: Session, brand_id: str, org_id: str) -> Brand:
    brand = session.get(Brand, brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Brand not found")
    return brand


def _mentioned_names(execution: PromptExecution) -> list[str]:
    try:
        return json.loads(execution.mentioned_brands or "[]")
    except (json.JSONDecodeError, TypeError):
        return []


def _cited_urls(execution: PromptExecution) -> list[dict]:
    try:
        return json.loads(execution.cited_urls or "[]")
    except (json.JSONDecodeError, TypeError):
        return []


def _prompt_label(session: Session, prompt_id: str) -> tuple[str, str] | None:
    """(text, status) for ANY prompt including archived -- for resolving a
    historical prompt_id into a display label. Returns None only for a
    genuine orphan (a prompt_id with no matching row at all), which should
    not happen post-CP0 but can still exist from data written before this
    fix landed."""
    prompt = session.get(Prompt, prompt_id)
    return (prompt.text, prompt.status) if prompt is not None else None


def get_executions(session: Session, brand_id: str, *, days: int | None = 30) -> list[PromptExecution]:
    """All PromptExecution rows across every AnalysisRun for this brand,
    optionally windowed to the last `days` (None = all-time)."""
    run_ids = list(session.exec(select(AnalysisRun.id).where(AnalysisRun.brand_id == brand_id)).all())
    if not run_ids:
        return []
    query = select(PromptExecution).where(PromptExecution.run_id.in_(run_ids))
    cutoff = _period_cutoff(days)
    if cutoff is not None:
        query = query.where(PromptExecution.executed_at >= cutoff)
    return list(session.exec(query).all())


# ---------------------------------------------------------------- competitors tab

# The matrix always renders all four PRD platform columns. Google AI Overviews
# has no public API, so it is never queried -- surfacing it as an explicitly
# untracked column is honest, where silently dropping it would read as "we
# checked and you score 0 there".
PLATFORMS: list[dict] = [
    {"key": "openai", "label": "ChatGPT", "available": True},
    {"key": "gemini", "label": "Gemini", "available": True},
    {"key": "google_ai", "label": "Google AI", "available": False,
     "note": "Google AI Overviews has no public API, so it is not queried."},
    {"key": "perplexity", "label": "Perplexity", "available": True},
]

VISIBILITY = "visibility"
SHARE_OF_VOICE = "share_of_voice"

# PRD § Visibility Trends: "Showing your brand and top 5 competitors by
# visibility. Others are tracked but not displayed."
MAX_TREND_COMPETITORS = 5


def _tracked_brands(session: Session, brand: Brand) -> list[tuple[str, str, bool]]:
    """(name, domain, is_owner) for the owned brand followed by its competitors."""
    return [(brand.name, brand.domain, True)] + [
        (c.name, c.domain, False) for c in list_competitors(session, brand.id)
    ]


def _mention_counts(executions: list[PromptExecution], names: list[str]) -> dict[str, int]:
    counts = {n: 0 for n in names}
    for e in executions:
        mentioned = set(_mentioned_names(e))
        for n in names:
            if n in mentioned:
                counts[n] += 1
    return counts


def _metric_value(mentions: int, *, executions: int, tracked_mentions: int, metric: str) -> float:
    """Visibility and Share of Voice differ only in the denominator (PRD § Data
    Derivation): executions on that platform vs. total cross-brand mentions."""
    denominator = tracked_mentions if metric == SHARE_OF_VOICE else executions
    return round(100 * mentions / denominator, 1) if denominator else 0.0


def share_of_voice(session: Session, brand_id: str, org_id: str, *, days: int = 30) -> dict:
    """Fraction of all mentions (across the owned brand + tracked competitors)
    that belong to each entity, aggregated across every platform.

    Deliberately unfiltered by Prompt/Topic.status: this keys on run_id and
    never touches the Prompt table, so archiving a prompt must never
    retroactively move historical Share-of-Voice numbers."""
    brand = _brand_or_404(session, brand_id, org_id)
    tracked = _tracked_brands(session, brand)
    names = [n for n, _, _ in tracked]
    executions = [e for e in get_executions(session, brand_id, days=days) if e.status != "error"]

    counts = _mention_counts(executions, names)
    total_mentions = sum(counts.values())
    rows = [
        {"brand": name, "domain": domain, "isOwner": is_owner, "mentions": counts[name],
         "shareOfVoice": round(100 * counts[name] / total_mentions, 1) if total_mentions else 0.0}
        for name, domain, is_owner in tracked
    ]
    rows.sort(key=lambda r: -r["shareOfVoice"])
    for i, row in enumerate(rows, start=1):
        row["rank"] = i

    owner = next((r for r in rows if r["isOwner"]), None)
    return {
        "period": days,
        "totalExecutions": len(executions),
        "totalMentions": total_mentions,
        "yourRank": owner["rank"] if owner else None,
        "yourShare": owner["shareOfVoice"] if owner else 0.0,
        "brandCount": len(rows),
        "rows": rows,
    }


def competitors_overview(session: Session, brand_id: str, org_id: str, *,
                         days: int = 30, metric: str = VISIBILITY) -> dict:
    """The Competitors tab heat-map: every tracked brand cross-tabulated against
    every AI platform (PRD § Competitor Matrix). Run-keyed, not Prompt-keyed --
    deliberately unfiltered by archived status, see share_of_voice's docstring.
    """
    brand = _brand_or_404(session, brand_id, org_id)
    metric = metric if metric in (VISIBILITY, SHARE_OF_VOICE) else VISIBILITY
    tracked = _tracked_brands(session, brand)
    names = [n for n, _, _ in tracked]
    executions = [e for e in get_executions(session, brand_id, days=days) if e.status != "error"]

    by_platform: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in executions:
        by_platform[e.platform].append(e)

    # counts[platform][brand_name] -- computed once, read by every row below.
    counts = {p: _mention_counts(execs, names) for p, execs in by_platform.items()}
    platform_totals = {p: sum(c.values()) for p, c in counts.items()}
    overall_counts = _mention_counts(executions, names)
    overall_tracked_mentions = sum(overall_counts.values())

    rows = []
    for name, domain, is_owner in tracked:
        cells = {}
        for platform in by_platform:
            mentions = counts[platform][name]
            cells[platform] = {
                "value": _metric_value(
                    mentions,
                    executions=len(by_platform[platform]),
                    tracked_mentions=platform_totals[platform],
                    metric=metric,
                ),
                "mentions": mentions,
                "executions": len(by_platform[platform]),
            }
        rows.append({
            "brand": name, "domain": domain, "isOwner": is_owner,
            "mentions": overall_counts[name],
            "overall": _metric_value(
                overall_counts[name],
                executions=len(executions),
                tracked_mentions=overall_tracked_mentions,
                metric=metric,
            ),
            # Retained under its original name so any caller still reading the
            # pre-matrix shape keeps working.
            "visibility": _metric_value(
                overall_counts[name], executions=len(executions),
                tracked_mentions=overall_tracked_mentions, metric=VISIBILITY,
            ),
            "cells": cells,
        })
    rows.sort(key=lambda r: (not r["isOwner"], -r["overall"]))

    return {
        "period": days,
        "metric": metric,
        "totalExecutions": len(executions),
        "platforms": [{**p, "executions": len(by_platform.get(p["key"], []))} for p in PLATFORMS],
        "rows": rows,
    }


def _bucket_by_day(executions: list[PromptExecution]) -> dict[str, list[PromptExecution]]:
    buckets: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in executions:
        buckets[e.executed_at.date().isoformat()].append(e)
    return buckets


def _series_for(executions: list[PromptExecution], *, key_name: str | None,
                platform: str | None, names: list[str], metric: str) -> float:
    """One metric value over one bucket of executions.

    key_name None means "the series is a platform" -- then the numerator is the
    owned brand (names[0]) restricted to that platform.
    """
    scope = [e for e in executions if platform is None or e.platform == platform]
    if not scope:
        return 0.0
    target = key_name or names[0]
    counts = _mention_counts(scope, names)
    return _metric_value(
        counts[target], executions=len(scope),
        tracked_mentions=sum(counts.values()), metric=metric,
    )


def trends(session: Session, brand_id: str, org_id: str, *, days: int = 90,
           group_by: str = "competitors", metric: str = VISIBILITY) -> dict:
    """Multi-series time series for the Visibility Trends card (PRD § Trends
    sub-view). One line per tracked brand, or per AI platform.

    Run-keyed -- deliberately unfiltered by archived status.
    """
    brand = _brand_or_404(session, brand_id, org_id)
    metric = metric if metric in (VISIBILITY, SHARE_OF_VOICE) else VISIBILITY
    group_by = "platforms" if group_by == "platforms" else "competitors"

    tracked = _tracked_brands(session, brand)
    names = [n for n, _, _ in tracked]

    # Two windows of equal length: the requested period, and the one directly
    # before it -- that pairing is what makes the sidebar delta mean "vs.
    # previous period" rather than "vs. yesterday".
    everything = [e for e in get_executions(session, brand_id, days=days * 2) if e.status != "error"]
    cutoff = _period_cutoff(days)
    current = [e for e in everything if cutoff is None or _aware(e.executed_at) >= cutoff]
    previous = [e for e in everything if cutoff is not None and _aware(e.executed_at) < cutoff]

    if group_by == "platforms":
        keys = [(p["key"], p["label"], False) for p in PLATFORMS if p["available"]]
        resolve = lambda key: (None, key)          # noqa: E731 -- (brand_name, platform)
    else:
        ranked = sorted(
            tracked,
            key=lambda t: (not t[2], -_mention_counts(current, names)[t[0]]),
        )
        kept = ranked[: MAX_TREND_COMPETITORS + 1]
        keys = [(name, name, is_owner) for name, _, is_owner in kept]
        resolve = lambda key: (key, None)          # noqa: E731

    buckets = _bucket_by_day(current)
    dates = sorted(buckets)

    series = []
    for key, label, is_owner in keys:
        brand_name, platform = resolve(key)
        points = [
            {"date": day, "value": _series_for(
                buckets[day], key_name=brand_name, platform=platform, names=names, metric=metric)}
            for day in dates
        ]
        now = _series_for(current, key_name=brand_name, platform=platform, names=names, metric=metric)
        before = _series_for(previous, key_name=brand_name, platform=platform, names=names, metric=metric)
        series.append({
            "key": key, "label": label, "isOwner": is_owner,
            "points": points,
            "value": now,
            # None (not 0) when there's no prior window to compare against, so
            # the UI can render "--" instead of a misleading flat delta.
            "delta": round(now - before, 1) if previous else None,
        })

    return {
        "period": days,
        "groupBy": group_by,
        "metric": metric,
        "dates": dates,
        "series": series,
        "truncated": max(len(tracked) - len(keys), 0) if group_by == "competitors" else 0,
        "totalExecutions": len(current),
        # Legacy single-line shape: owned brand visibility per day.
        "points": [
            {"date": day,
             "visibility": round(100 * sum(1 for e in execs if e.status == "mentioned") / len(execs), 1),
             "total": len(execs)}
            for day, execs in sorted(buckets.items())
        ],
    }


# ---------------------------------------------------------------- citation tab

# The Citation tab's filter bar (PRD § Filter Bar) governs every section at
# once, so all seven citation endpoints take the same filter object.
CITATION_TYPES = ["earned", "social", "owned", "competitor"]
CONTENT_TYPES = ["website", "blog", "news", "document", "video", "social_post"]

# PRD § Top Prompt Movers: "only shows prompts with >= 5% change".
DEFAULT_MOVER_THRESHOLD = 5.0
DEFAULT_PER_PAGE = 25


@dataclass(frozen=True)
class CitationFilters:
    """None means "no filter applied"; an empty set would mean "match nothing",
    which is never what an untouched multi-select should do."""
    citation_types: frozenset[str] | None = None
    content_types: frozenset[str] | None = None
    topic_ids: frozenset[str] | None = None
    platforms: frozenset[str] | None = None


def _csv_set(value: str | None) -> frozenset[str] | None:
    if not value:
        return None
    items = {v.strip() for v in value.split(",") if v.strip()}
    return frozenset(items) or None


def parse_citation_filters(*, citation_type: str | None = None, content_type: str | None = None,
                           topics: str | None = None, platforms: str | None = None) -> CitationFilters:
    """Builds the filter object from comma-separated query params."""
    return CitationFilters(
        citation_types=_csv_set(citation_type),
        content_types=_csv_set(content_type),
        topic_ids=_csv_set(topics),
        platforms=_csv_set(platforms),
    )


def _prompt_topic_map(session: Session, brand_id: str) -> dict[str, str]:
    topic_ids = list(session.exec(select(Topic.id).where(Topic.brand_id == brand_id)).all())
    if not topic_ids:
        return {}
    return {
        p.id: p.topic_id
        for p in session.exec(select(Prompt).where(Prompt.topic_id.in_(topic_ids))).all()
    }


def _citation_out(c: dict) -> dict:
    """Normalise a stored cited-URL dict to the camelCase the frontend types
    declare. The rows are persisted via dataclasses.asdict, so they arrive in
    snake_case; serving them raw left citationCategory/isPrimaryMention
    undefined on the client.

    "Context mention" is the complement of "primary mention": the URL was cited
    in the answer, but not next to the brand name (see parser.py's
    _PRIMARY_MENTION_WINDOW).
    """
    primary = bool(c.get("is_primary_mention"))
    return {
        "url": c.get("url", ""),
        "domain": c.get("domain", ""),
        "type": c.get("type", "website"),
        "citationCategory": c.get("citation_category", "earned"),
        "isPrimaryMention": primary,
        "isContextMention": not primary,
    }


def _citation_matches(c: dict, f: CitationFilters) -> bool:
    if f.citation_types and c.get("citation_category", "earned") not in f.citation_types:
        return False
    if f.content_types and c.get("type", "website") not in f.content_types:
        return False
    return True


def _scoped_executions(session: Session, brand_id: str, *, days: int | None,
                       f: CitationFilters) -> list[PromptExecution]:
    """Executions narrowed by the platform and topic filters. Citation-type and
    content-type filters apply to individual cited URLs, not executions, so
    they are applied later by _citation_matches."""
    executions = [e for e in get_executions(session, brand_id, days=days) if e.status != "error"]
    if f.platforms:
        executions = [e for e in executions if e.platform in f.platforms]
    if f.topic_ids:
        topic_of = _prompt_topic_map(session, brand_id)
        executions = [e for e in executions if topic_of.get(e.prompt_id) in f.topic_ids]
    return executions


def _split_periods(session: Session, brand_id: str, *, days: int,
                   f: CitationFilters) -> tuple[list[PromptExecution], list[PromptExecution]]:
    """(current window, immediately preceding window of the same length).
    days falsy = all time, in which case there is no preceding window."""
    everything = _scoped_executions(session, brand_id, days=days * 2 if days else None, f=f)
    cutoff = _period_cutoff(days)
    if cutoff is None:
        return everything, []
    return (
        [e for e in everything if _aware(e.executed_at) >= cutoff],
        [e for e in everything if _aware(e.executed_at) < cutoff],
    )


def _share_of(executions: list[PromptExecution], *, domain: str, f: CitationFilters) -> tuple[float, int, int]:
    """(share %, citations referencing `domain`, total citations) over a window.

    PRD § Citation Share: citations referencing the brand domain ÷ total
    distinct citations. extract_cited_urls already de-duplicates by domain
    within one answer, so one citation == one (answer, domain) pair.
    """
    own = total = 0
    for e in executions:
        for c in _cited_urls(e):
            if not _citation_matches(c, f):
                continue
            total += 1
            if c.get("domain") == domain:
                own += 1
    return (round(100 * own / total, 2) if total else 0.0), own, total


def citation_share(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                   f: CitationFilters | None = None) -> dict:
    """KPI + dual-series chart for the Citation Share card (PRD § Citation Share)."""
    brand = _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    domain = brand.domain
    current, previous = _split_periods(session, brand_id, days=days, f=f)

    value, own, total = _share_of(current, domain=domain, f=f)
    prev_value, _, prev_total = _share_of(previous, domain=domain, f=f)

    def _series(executions: list[PromptExecution]) -> list[dict]:
        return [
            {"date": day, "value": _share_of(execs, domain=domain, f=f)[0]}
            for day, execs in sorted(_bucket_by_day(executions).items())
        ]

    return {
        "period": days,
        "domain": domain,
        "value": value,
        "citations": own,
        "totalCitations": total,
        # None, not 0 -- "no prior window" and "prior window was zero" are
        # different statements and the UI renders them differently.
        "delta": round(value - prev_value, 2) if prev_total else None,
        "previousValue": prev_value if prev_total else None,
        "current": _series(current),
        "previous": _series(previous),
    }


def _domain_stats(executions: list[PromptExecution], f: CitationFilters) -> tuple[dict[str, dict], int]:
    stats: dict[str, dict] = {}
    total = 0
    for e in executions:
        for raw in _cited_urls(e):
            if not _citation_matches(raw, f):
                continue
            c = _citation_out(raw)
            domain = c["domain"]
            if not domain:
                continue
            total += 1
            row = stats.setdefault(domain, {
                "domain": domain, "citations": 0, "contextMentions": 0, "primaryMentions": 0,
                "category": c["citationCategory"], "type": c["type"],
                "lastCitedAt": None, "sampleUrl": c["url"],
            })
            row["citations"] += 1
            row["primaryMentions" if c["isPrimaryMention"] else "contextMentions"] += 1
            stamp = _aware(e.executed_at).isoformat()
            if row["lastCitedAt"] is None or stamp > row["lastCitedAt"]:
                row["lastCitedAt"] = stamp
    return stats, total


def citation_rank(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                  f: CitationFilters | None = None) -> dict:
    """Ordinal rank of the brand's own domain among all cited domains, plus the
    ranked list the card scrolls through (PRD § Citation Rank)."""
    brand = _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    current, previous = _split_periods(session, brand_id, days=days, f=f)

    stats, total = _domain_stats(current, f)
    prev_stats, prev_total = _domain_stats(previous, f)

    ordered = sorted(stats.values(), key=lambda r: (-r["citations"], r["domain"]))
    rows = []
    for i, r in enumerate(ordered, start=1):
        share = round(100 * r["citations"] / total, 1) if total else 0.0
        prev = prev_stats.get(r["domain"])
        prev_share = round(100 * prev["citations"] / prev_total, 1) if prev and prev_total else None
        rows.append({
            "rank": i, "domain": r["domain"], "citations": r["citations"], "share": share,
            "delta": round(share - prev_share, 1) if prev_share is not None else None,
            "isOwned": r["domain"] == brand.domain,
        })

    own = next((r for r in rows if r["isOwned"]), None)
    return {
        "period": days,
        "domain": brand.domain,
        "rank": own["rank"] if own else None,
        "share": own["share"] if own else 0.0,
        "delta": own["delta"] if own else None,
        "domainCount": len(rows),
        "rows": rows,
    }


def citation_categories(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                        f: CitationFilters | None = None) -> dict:
    """Stacked-bar breakdown. All four PRD categories are always returned, even
    at zero, so the bar's checkbox row does not reshuffle as data changes.
    Run-keyed -- deliberately unfiltered by archived status."""
    _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    counts: dict[str, int] = defaultdict(int)
    for e in _scoped_executions(session, brand_id, days=days, f=f):
        for c in _cited_urls(e):
            # Deliberately ignores f.citation_types: this section IS the
            # citation-type filter's control surface, so it must keep showing
            # every category's count while some of them are deselected.
            if f.content_types and c.get("type", "website") not in f.content_types:
                continue
            counts[c.get("citation_category", "earned")] += 1
    total = sum(counts.values())
    return {
        "period": days,
        "total": total,
        "categories": [
            {"category": k, "count": counts[k],
             "percent": round(100 * counts[k] / total, 1) if total else 0.0}
            for k in CITATION_TYPES
        ],
    }


def citations(session: Session, brand_id: str, org_id: str, *, days: int = 30,
              category: str | None = None, f: CitationFilters | None = None) -> dict:
    """Flat list of individual citation events. Run-keyed -- deliberately
    unfiltered by archived status (emits promptId only, doesn't resolve prompt
    text, so a stale label is not a concern here)."""
    _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    rows = []
    for e in _scoped_executions(session, brand_id, days=days, f=f):
        for c in _cited_urls(e):
            if category and c.get("citation_category") != category:
                continue
            if not _citation_matches(c, f):
                continue
            rows.append({**_citation_out(c), "platform": e.platform, "promptId": e.prompt_id,
                         "executedAt": _aware(e.executed_at).isoformat()})
    rows.sort(key=lambda r: r["executedAt"], reverse=True)
    return {"period": days, "filter": category, "rows": rows}


_DOMAIN_SORTS = {
    "recent": lambda r: (r["lastCitedAt"] or "", r["citations"]),
    "context": lambda r: (r["contextMentions"], r["citations"]),
    "primary": lambda r: (r["primaryMentions"], r["citations"]),
}


def top_citation_domains(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                         search: str | None = None, sort_by: str = "recent",
                         page: int = 1, per_page: int = DEFAULT_PER_PAGE,
                         f: CitationFilters | None = None) -> dict:
    """The full-width ranked domain table (PRD § Top Citation Domains):
    sortable by Most Recent / Context Mentions / Primary Mentions, searchable
    by domain, paginated at 25 rows."""
    brand = _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    sort_by = sort_by if sort_by in _DOMAIN_SORTS else "recent"
    current, previous = _split_periods(session, brand_id, days=days, f=f)

    stats, total = _domain_stats(current, f)
    prev_stats, prev_total = _domain_stats(previous, f)

    rows = []
    for r in stats.values():
        # Search filters the finished rows rather than the raw citations, so
        # the share percentages stay denominated against the whole period.
        if search and search.lower() not in r["domain"].lower():
            continue
        share = round(100 * r["citations"] / total, 1) if total else 0.0
        prev = prev_stats.get(r["domain"])
        prev_share = round(100 * prev["citations"] / prev_total, 1) if prev and prev_total else None
        rows.append({
            **r, "share": share,
            "delta": round(share - prev_share, 1) if prev_share is not None else None,
            "isOwned": r["domain"] == brand.domain,
        })

    rows.sort(key=_DOMAIN_SORTS[sort_by], reverse=True)
    for i, r in enumerate(rows, start=1):
        r["rank"] = i

    per_page = max(1, per_page)
    total_pages = max(1, math.ceil(len(rows) / per_page))
    page = min(max(1, page), total_pages)
    start = (page - 1) * per_page

    return {
        "period": days, "sortBy": sort_by, "search": search or "",
        "totalCitations": total,
        "rows": rows[start:start + per_page],
        "page": page, "perPage": per_page, "total": len(rows), "totalPages": total_pages,
    }


def sentiment_summary(session: Session, brand_id: str, org_id: str, *, days: int = 30) -> dict:
    """Per-brand positive/neutral/negative mention counts -- the Sentiment
    sub-view's grouped bar chart (PRD § Sentiment Sub-view).

    Returns an explicit 'not enabled' shape until the Beta flag is on --
    PromptExecution.sentiment stays None until then (see services/sentiment.py).
    Run-keyed -- deliberately unfiltered by archived status."""
    from app.config import settings
    brand = _brand_or_404(session, brand_id, org_id)
    tracked = _tracked_brands(session, brand)
    if not settings.SENTIMENT_BETA_ENABLED:
        return {
            "enabled": False, "period": days, "rows": [], "counts": {},
            "disabledReason": "Sentiment is behind a Beta flag until its accuracy is "
                              "evaluated against human labels (PRD risk register).",
        }

    executions = [e for e in get_executions(session, brand_id, days=days) if e.status != "error"]
    per_brand: dict[str, dict[str, int]] = {
        name: {"positive": 0, "neutral": 0, "negative": 0} for name, _, _ in tracked
    }
    overall: dict[str, int] = defaultdict(int)
    for e in executions:
        if not e.sentiment:
            continue
        overall[e.sentiment] += 1
        mentioned = set(_mentioned_names(e))
        for name in per_brand:
            if name in mentioned:
                per_brand[name][e.sentiment] = per_brand[name].get(e.sentiment, 0) + 1

    rows = [
        {"brand": name, "isOwner": is_owner, **per_brand[name],
         "total": sum(per_brand[name].values())}
        for name, _, is_owner in tracked
    ]
    rows.sort(key=lambda r: (not r["isOwner"], -r["total"]))
    return {"enabled": True, "period": days, "rows": rows, "counts": dict(overall)}


# ---------------------------------------------------------------- prompt tab


_SLUG_SPLIT = re.compile(r"[-_/]+")


def _title_from_url(url: str) -> str:
    """Readable label for a cited page. We only crawl the customer's own site,
    so third-party page titles aren't available -- the last path segment is the
    honest stand-in, and the full URL is always one click away in the UI."""
    path = urlparse(url).path.rstrip("/")
    slug = path.rsplit("/", 1)[-1] if path else ""
    slug = slug.rsplit(".", 1)[0]
    words = [w for w in _SLUG_SPLIT.split(slug) if w]
    return " ".join(w.capitalize() for w in words) if words else urlparse(url).netloc


def missed_coverage(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                    f: CitationFilters | None = None) -> dict:
    """Pages AI engines cited in answers that did NOT mention the brand
    (PRD § Missed Coverage Opportunities). Each one is a page winning a query
    you are absent from -- ordered by citation count descending.
    """
    brand = _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    pages: dict[str, dict] = {}
    for e in _scoped_executions(session, brand_id, days=days, f=f):
        if e.status == "mentioned":
            continue
        for raw in _cited_urls(e):
            if not _citation_matches(raw, f):
                continue
            c = _citation_out(raw)
            if c["domain"] == brand.domain or not c["url"]:
                continue
            row = pages.setdefault(c["url"], {
                "url": c["url"], "domain": c["domain"], "type": c["type"],
                "title": _title_from_url(c["url"]), "citations": 0, "platforms": set(),
            })
            row["citations"] += 1
            row["platforms"].add(e.platform)

    rows = sorted(pages.values(), key=lambda r: (-r["citations"], r["domain"]))
    for r in rows:
        r["platforms"] = sorted(r["platforms"])
    return {"period": days, "rows": rows}


def top_prompt_movers(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                      threshold: float = DEFAULT_MOVER_THRESHOLD,
                      f: CitationFilters | None = None) -> dict:
    """Prompts whose mention rate shifted most between the first and second
    half of the period. PRD threshold is 5 percentage points."""
    _brand_or_404(session, brand_id, org_id)
    f = f or CitationFilters()
    by_prompt: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in _scoped_executions(session, brand_id, days=days, f=f):
        by_prompt[e.prompt_id].append(e)

    cutoff = _period_cutoff(days / 2) if days else None
    rows = []
    for prompt_id, execs in by_prompt.items():
        if cutoff is None:
            # All-time: split at the midpoint of this prompt's own history so a
            # brand with no date window still gets a meaningful comparison.
            ordered = sorted(execs, key=lambda e: _aware(e.executed_at))
            mid = len(ordered) // 2
            older, newer = ordered[:mid], ordered[mid:]
        else:
            older = [e for e in execs if _aware(e.executed_at) < cutoff]
            newer = [e for e in execs if _aware(e.executed_at) >= cutoff]
        if not older or not newer:
            continue
        old_rate = 100 * sum(1 for e in older if e.status == "mentioned") / len(older)
        new_rate = 100 * sum(1 for e in newer if e.status == "mentioned") / len(newer)
        delta = new_rate - old_rate
        if abs(delta) < threshold:
            continue
        label = _prompt_label(session, prompt_id)
        if label is None:
            logger.warning("top_prompt_movers: prompt %s has no matching row (orphaned execution)", prompt_id)
            continue
        text, status = label
        if status == ARCHIVED:
            continue
        rows.append({"promptId": prompt_id, "text": text,
                     "previousVisibility": round(old_rate, 1), "currentVisibility": round(new_rate, 1),
                     "delta": round(delta, 1)})
    rows.sort(key=lambda m: -abs(m["delta"]))
    return {"period": days, "threshold": threshold, "rows": rows}


# ---------------------------------------------------------------- prompts CRUD


def list_prompts(session: Session, brand_id: str, org_id: str, *,
                 topic_id: str | None = None, include_archived: bool = False) -> list[dict]:
    brand = _brand_or_404(session, brand_id, org_id)
    out = []
    for topic, prompts in get_topics_with_prompts(session, brand.id, include_archived=include_archived):
        if topic_id and topic.id != topic_id:
            continue
        out += [{"id": p.id, "topicId": topic.id, "text": p.text, "status": p.status} for p in prompts]
    return out


TREND_STABLE_BAND = 5.0     # percentage points; below this a prompt reads "stable"
LOW_VISIBILITY = 10.0       # PRD § Prompt List Table: sentiment badge "Bad < 10%"
DETAIL_CHART_DAYS = 14      # PRD § Charts: "Show last 14 days"


def _visibility_of(executions: list[PromptExecution]) -> float:
    valid = [e for e in executions if e.status != "error"]
    if not valid:
        return 0.0
    return round(100 * sum(1 for e in valid if e.status == "mentioned") / len(valid), 1)


def _trend_of(executions: list[PromptExecution]) -> str:
    """up / down / stable, comparing the older and newer halves of this
    prompt's own execution history."""
    ordered = sorted((e for e in executions if e.status != "error"), key=lambda e: _aware(e.executed_at))
    if len(ordered) < 2:
        return "stable"
    mid = len(ordered) // 2
    delta = _visibility_of(ordered[mid:]) - _visibility_of(ordered[:mid])
    if delta >= TREND_STABLE_BAND:
        return "up"
    if delta <= -TREND_STABLE_BAND:
        return "down"
    return "stable"


def _top_engine(executions: list[PromptExecution]) -> str | None:
    """Platform with the highest mention rate for this prompt."""
    by_platform: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in executions:
        if e.status != "error":
            by_platform[e.platform].append(e)
    if not by_platform:
        return None
    return max(by_platform, key=lambda p: (_visibility_of(by_platform[p]), len(by_platform[p])))


def prompts_overview(session: Session, brand_id: str, org_id: str, *, days: int = 30,
                     topic_id: str | None = None, include_archived: bool = False) -> dict:
    """Prompts grouped by topic with the per-prompt and per-topic metrics the
    Prompt tab's accordion needs (PRD § Prompt List Table).

    One pass over the brand's executions feeds every row -- the naive shape
    (one query per prompt) was 30+ round trips for a typical brand.
    """
    brand = _brand_or_404(session, brand_id, org_id)
    by_prompt: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in get_executions(session, brand_id, days=days):
        by_prompt[e.prompt_id].append(e)

    topics = []
    for topic, prompts in get_topics_with_prompts(session, brand.id, include_archived=include_archived):
        if topic_id and topic.id != topic_id:
            continue
        rows = []
        topic_executions: list[PromptExecution] = []
        for p in prompts:
            execs = by_prompt.get(p.id, [])
            topic_executions += execs
            valid = [e for e in execs if e.status != "error"]
            mentions = sum(1 for e in valid if e.status == "mentioned")
            visibility = _visibility_of(execs)
            rows.append({
                "id": p.id, "topicId": topic.id, "text": p.text, "status": p.status,
                "visibility": visibility,
                "executions": len(execs),
                "mentions": mentions,
                "mentionRate": round(100 * mentions / len(valid), 1) if valid else 0.0,
                "trend": _trend_of(execs),
                "topEngine": _top_engine(execs),
                # PRD calls this a "sentiment badge", but its rule is purely a
                # visibility threshold -- naming it for what it measures.
                "health": "bad" if visibility < LOW_VISIBILITY else "good",
                # Branded prompts are excluded from the AI Citation score, and
                # a user staring at a 100% row deserves to know why.
                "branded": mentions_name(p.text, brand.name),
            })
        topics.append({
            "id": topic.id, "name": topic.name, "status": topic.status,
            "visibility": _visibility_of(topic_executions),
            "executions": len(topic_executions),
            "promptCount": len(rows),
            "prompts": rows,
        })

    return {"period": days, "topics": topics}


def prompt_detail(session: Session, prompt_id: str, org_id: str) -> dict:
    """Metric cards, the two charts, and full execution history for the
    slide-over panel (PRD § Prompt Detail Slide-over Panel)."""
    prompt = _prompt_or_404(session, prompt_id, org_id)
    topic = session.get(Topic, prompt.topic_id)
    brand = session.get(Brand, topic.brand_id)
    competitor_names = [c.name for c in list_competitors(session, topic.brand_id)]

    run_ids = list(session.exec(select(AnalysisRun.id).where(AnalysisRun.brand_id == topic.brand_id)).all())
    executions = list(session.exec(
        select(PromptExecution)
        .where(PromptExecution.prompt_id == prompt_id, PromptExecution.run_id.in_(run_ids))
        .order_by(PromptExecution.executed_at.desc())
    ).all()) if run_ids else []

    valid = [e for e in executions if e.status != "error"]
    mentions = sum(1 for e in valid if e.status == "mentioned")

    # Daily visibility, last 14 days (PRD).
    cutoff = _period_cutoff(DETAIL_CHART_DAYS)
    recent = [e for e in executions if cutoff is None or _aware(e.executed_at) >= cutoff]
    daily = [
        {"date": day, "value": _visibility_of(execs), "total": len(execs)}
        for day, execs in sorted(_bucket_by_day(recent).items())
    ]

    by_platform: dict[str, list[PromptExecution]] = defaultdict(list)
    for e in valid:
        by_platform[e.platform].append(e)
    by_engine = [
        {"platform": p, "mentionRate": _visibility_of(execs), "executions": len(execs)}
        for p, execs in sorted(by_platform.items())
    ]

    return {
        "id": prompt.id, "text": prompt.text, "status": prompt.status,
        "topicId": prompt.topic_id, "topicName": topic.name if topic else "",
        "branded": mentions_name(prompt.text, brand.name) if brand else False,
        "visibility": _visibility_of(executions),
        "executions": len(executions),
        "mentions": mentions,
        "mentionRate": round(100 * mentions / len(valid), 1) if valid else 0.0,
        "trend": _trend_of(executions),
        "topEngine": _top_engine(executions),
        "dailyVisibility": daily,
        "mentionRateByEngine": by_engine,
        "history": [
            {
                "platform": e.platform,
                # PRD § Execution History Table adds a fourth status the parser
                # never stores: "Brand + Competitors" is "mentioned" that also
                # named a tracked rival. Derived here rather than persisted so
                # editing the competitor list reclassifies history correctly.
                "status": (
                    "brand_and_competitors"
                    if e.status == "mentioned" and any(n in _mentioned_names(e) for n in competitor_names)
                    else e.status
                ),
                "competitors": [n for n in competitor_names if n in _mentioned_names(e)],
                "sentiment": e.sentiment,
                "citedUrls": [_citation_out(c) for c in _cited_urls(e)],
                "rawResponse": e.raw_response,
                "executedAt": _aware(e.executed_at).isoformat(),
            }
            for e in executions
        ],
    }


def create_prompt(session: Session, *, topic_id: str, text: str, org_id: str) -> dict:
    topic = session.get(Topic, topic_id)
    if topic is None:
        raise AppError(404, "NOT_FOUND", "Topic not found")
    brand = session.get(Brand, topic.brand_id)
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Topic not found")
    text = text.strip()[:500]
    if len(text) < 10:
        raise AppError(422, "INVALID_PROMPT", "Prompt text must be at least 10 characters", field="text")
    prompt = Prompt(topic_id=topic_id, text=text)
    session.add(prompt)
    session.commit()
    session.refresh(prompt)
    return {"id": prompt.id, "topicId": topic_id, "text": prompt.text, "status": prompt.status}


_VALID_PROMPT_STATUSES = {ACTIVE, PAUSED, ARCHIVED}


def update_prompt(session: Session, prompt_id: str, org_id: str, *,
                  text: str | None = None, status: str | None = None,
                  topic_id: str | None = None) -> dict:
    prompt = _prompt_or_404(session, prompt_id, org_id)
    if text is not None:
        text = text.strip()
        if len(text) < 10:
            raise AppError(422, "INVALID_PROMPT", "Prompt text must be at least 10 characters", field="text")
        prompt.text = text[:500]
    if status is not None:
        if status not in _VALID_PROMPT_STATUSES:
            raise AppError(422, "INVALID_STATUS", f"status must be one of {sorted(_VALID_PROMPT_STATUSES)}", field="status")
        prompt.status = status
    if topic_id is not None:
        # Same-brand, not merely same-org: prompt_detail derives its run_ids
        # from topic.brand_id, so moving a prompt to another brand in the SAME
        # org would pass an org-only check yet silently report zero executions
        # afterward -- a data-integrity bug disguised as a permissions bug.
        dest_topic = session.get(Topic, topic_id)
        src_topic = session.get(Topic, prompt.topic_id)
        if dest_topic is None or src_topic is None or dest_topic.brand_id != src_topic.brand_id:
            raise AppError(404, "NOT_FOUND", "Topic not found", field="topicId")
        dest_brand = session.get(Brand, dest_topic.brand_id)
        if dest_brand is None or dest_brand.org_id != org_id:
            raise AppError(404, "NOT_FOUND", "Topic not found", field="topicId")
        prompt.topic_id = topic_id
    session.add(prompt)
    session.commit()
    session.refresh(prompt)
    return {"id": prompt.id, "topicId": prompt.topic_id, "text": prompt.text, "status": prompt.status}


def archive_prompt(session: Session, prompt_id: str, org_id: str) -> dict:
    """Archives (never hard-deletes) so PromptExecution history stays intact.
    Re-submitting this id via save_topics, or PATCHing status="active", both
    reactivate it."""
    prompt = _prompt_or_404(session, prompt_id, org_id)
    prompt.status = ARCHIVED
    session.add(prompt)
    session.commit()
    session.refresh(prompt)
    return {"id": prompt.id, "topicId": prompt.topic_id, "text": prompt.text, "status": prompt.status}


def _prompt_or_404(session: Session, prompt_id: str, org_id: str) -> Prompt:
    prompt = session.get(Prompt, prompt_id)
    if prompt is None:
        raise AppError(404, "NOT_FOUND", "Prompt not found")
    topic = session.get(Topic, prompt.topic_id)
    brand = session.get(Brand, topic.brand_id) if topic else None
    if brand is None or brand.org_id != org_id:
        raise AppError(404, "NOT_FOUND", "Prompt not found")
    return prompt


# ---------------------------------------------------------------- brand authority tab


def brand_authority_detail(session: Session, brand_id: str, org_id: str) -> dict:
    """Everything the Brand Authority tab needs: the same score the GEO Audit
    dimension shows (computed identically, via scoring._brand_authority, so
    the two numbers can never drift apart), the tier-by-tier evidence behind it
    when the keyless proxy produced it, and a same-scale comparison against
    every tracked competitor.
    """
    from app.services.authority import get_cached_authority
    from app.services.authority.proxy import (
        collect_evidence, latest_run_executions, score_evidence,
    )
    from app.services.scoring import AUTHORITY_PROVIDER_LABELS, _brand_authority
    from app.services.util import clean_domain

    brand = _brand_or_404(session, brand_id, org_id)
    domain = clean_domain(brand.domain)
    result = get_cached_authority(session, domain)

    if result is None or result.score_normalized is None:
        return {
            "domain": domain, "status": "pending", "score": None, "provider": None,
            "providerLabel": None, "summary": None, "findings": [], "evidence": None,
            "competitors": _competitor_authority_rows(session, brand),
        }

    score, summary, findings = _brand_authority(result)

    evidence = None
    if result.provider == "citation_proxy":
        executions = latest_run_executions(session, brand.id)
        raw = collect_evidence(session, executions, brand_name=brand.name, owned_domain=domain) if executions else None
        if raw is not None:
            _score, proxy_summary, breakdown = score_evidence(raw)
            comparable, _s, _b = score_evidence(raw, unbranded_only=True)
            evidence = {
                "tiers": breakdown,
                # Your own row on the competitor table's axis -- deliberately
                # lower than the headline, because it ignores everything found
                # via prompts that named you. See score_evidence's docstring.
                "comparableScore": comparable,
                # Everything we looked at but did NOT count, with the reason --
                # so a lower score is auditable rather than mysterious, and the
                # namesake domains we now exclude are visible as excluded.
                "rejected": raw["rejected"],
                "citedUrlCount": raw["citedUrlCount"],
                "verifiedDomainCount": raw["verifiedDomainCount"],
                "proxySummary": proxy_summary,
            }

    return {
        "domain": domain, "status": "scored", "score": round(score),
        "provider": result.provider,
        "providerLabel": AUTHORITY_PROVIDER_LABELS.get(result.provider, result.provider),
        "summary": summary,
        "findings": [
            {"severity": f.severity, "title": f.title, "detail": f.detail}
            for f in findings
        ],
        "evidence": evidence,
        "competitors": _competitor_authority_rows(session, brand),
    }


def _competitor_authority_rows(session: Session, brand: Brand) -> list[dict]:
    """Apples-to-apples comparison including the owned brand.

    Under the citation proxy this is computed live in unbranded-only mode
    rather than read from BrandAuthorityCache -- see score_evidence's docstring:
    the cached score uses all evidence, which is only comparable for
    competitors (they have no branded prompts). Scoring everyone on the
    category questions alone is the only way the owned brand's row belongs on
    the same axis as the rest.

    With a real provider (Open PageRank) there's no such asymmetry, so the
    cached scores are used directly.
    """
    from app.services.authority import get_authority_provider, get_cached_authority
    from app.services.authority.proxy import (
        CitationProxyProvider, collect_evidence, latest_run_executions, score_evidence,
    )
    from app.services.scoring import AUTHORITY_PROVIDER_LABELS
    from app.services.util import clean_domain

    tracked = [(brand.name, brand.domain, True)] + [
        (c.name, c.domain, False) for c in list_competitors(session, brand.id)
    ]

    using_proxy = isinstance(get_authority_provider(session, brand.id), CitationProxyProvider)
    executions = latest_run_executions(session, brand.id) if using_proxy else []
    owned_domain = clean_domain(brand.domain)

    rows = []
    for name, domain, is_owner in tracked:
        score = None
        label = None
        if using_proxy and executions:
            evidence = collect_evidence(session, executions, brand_name=name, owned_domain=owned_domain)
            if evidence is not None:
                score, _summary, _bd = score_evidence(evidence, unbranded_only=True)
            label = AUTHORITY_PROVIDER_LABELS.get("citation_proxy")
        else:
            result = get_cached_authority(session, clean_domain(domain))
            if result is not None:
                score = result.score_normalized
                label = AUTHORITY_PROVIDER_LABELS.get(result.provider, result.provider)
        rows.append({"name": name, "domain": domain, "isOwner": is_owner,
                     "score": score, "providerLabel": label})

    rows.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0)))
    return rows
