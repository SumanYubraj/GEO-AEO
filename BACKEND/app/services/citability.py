"""
services/citability.py
======================
Per-page "AI citability" score (0-100) — a single composite that answers:
"how ready is THIS page to be quoted by an AI engine?"

This is the per-page analogue of the site-wide scorecard. The competitor's
report shows numbers like "blog_post 19/100"; this module produces the same
kind of per-page figure from the signals the crawler already extracted, so we
never have to re-fetch anything.

Pure functions only — input is a CrawledPage-shaped object, output is a
dataclass. No DB, no network: fully unit-testable.

NOTE: this does NOT feed the GEO scorecard's overall/dimension math. It is an
extra, page-level diagnostic surfaced in the crawl details.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from app.models import PageType

MIN_DEPTH_WORDS = 300

# Per page-type, the Schema.org @type(s) an AI engine expects to find.
# A page that has *some* schema but not the expected type is only half-credited —
# this mirrors the competitor's "missing expected schema markup" finding.
EXPECTED_SCHEMA: dict[str, set[str]] = {
    PageType.homepage: {"Organization", "WebSite", "LocalBusiness"},
    PageType.blog:     {"Article", "BlogPosting", "NewsArticle"},
    PageType.service:  {"Service", "Product", "WebPage"},
    PageType.about:    {"Organization", "AboutPage", "WebPage"},
    PageType.pricing:  {"Product", "Offer", "WebPage"},
    PageType.contact:  {"ContactPage", "LocalBusiness", "Organization"},
    PageType.general:  {"WebPage", "Article"},
}

# Component weights — must sum to 100.
_WEIGHTS = {
    "schema":     20,   # expected JSON-LD present
    "statistics": 20,   # concrete evidence / data
    "author":     15,   # named authorship (E-E-A-T)
    "depth":      15,   # enough substance to quote
    "date":       10,   # freshness signal
    "https":      5,
    "single_h1":  5,
    "ext_links":  5,    # cites outside sources
    "meta_desc":  5,
}


@dataclass
class CitabilityComponent:
    key: str
    label: str
    points: int     # points awarded
    max: int        # points available
    ok: bool        # fully credited?


@dataclass
class CitabilityResult:
    score: int                   # 0-100
    band: str                    # "critical" | "weak" | "fair" | "strong"
    components: list[CitabilityComponent] = field(default_factory=list)


def _band(score: int) -> str:
    if score >= 80:
        return "strong"
    if score >= 60:
        return "fair"
    if score >= 40:
        return "weak"
    return "critical"


def _schema_points(page) -> tuple[int, bool]:
    """20 if the expected type is present, 10 if some schema but wrong type, else 0."""
    if not page.has_schema_org:
        return 0, False
    try:
        types = set(json.loads(page.schema_types or "[]"))
    except (json.JSONDecodeError, TypeError):
        types = set()
    expected = EXPECTED_SCHEMA.get(page.page_type, EXPECTED_SCHEMA[PageType.general])
    if types & expected:
        return _WEIGHTS["schema"], True
    return _WEIGHTS["schema"] // 2, False    # has schema, but not what this page needs


def page_citability(page) -> CitabilityResult:
    """Compute the 0-100 citability score for a single crawled page."""
    comps: list[CitabilityComponent] = []

    def add(key: str, label: str, ok: bool, *, points: int | None = None):
        full = _WEIGHTS[key]
        pts = full if (points is None and ok) else (points if points is not None else 0)
        comps.append(CitabilityComponent(key, label, pts, full, pts == full))

    schema_pts, schema_ok = _schema_points(page)
    comps.append(CitabilityComponent(
        "schema", "Expected schema", schema_pts, _WEIGHTS["schema"], schema_ok))

    add("statistics", "Statistics / evidence", page.has_statistics)
    add("author", "Named author", page.has_author)
    add("depth", f"Depth (≥{MIN_DEPTH_WORDS} words)", page.word_count >= MIN_DEPTH_WORDS)
    add("date", "Publish / update date", page.has_date)
    add("https", "Served over HTTPS", page.is_https)
    add("single_h1", "Single clear H1", page.h1_count == 1)
    add("ext_links", "Cites external sources", page.has_ext_links)
    add("meta_desc", "Meta description", bool(page.meta_desc))

    score = sum(c.points for c in comps)
    return CitabilityResult(score=score, band=_band(score), components=comps)


def citability_dict(page) -> dict:
    """camelCase JSON for the frontend."""
    r = page_citability(page)
    return {
        "score": r.score,
        "band": r.band,
        "components": [
            {"key": c.key, "label": c.label, "points": c.points,
             "max": c.max, "ok": c.ok}
            for c in r.components
        ],
    }
