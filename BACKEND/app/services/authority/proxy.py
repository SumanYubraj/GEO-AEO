"""
services/authority/proxy.py
============================
Brand Authority estimated from AI-search citation evidence -- the keyless
provider used when OPEN_PAGE_RANK_API_KEY isn't set.

WHAT CHANGED AND WHY
--------------------
The original version scored ~100/100 for essentially any real company. Four
reasons, all fixed here:

  1. It counted every domain cited in answers about the brand, without ever
     checking whether the page mentioned the brand at all -- so aurigaspa.com
     (an unrelated Italian company), aurtech.com and auriga.com all counted as
     Auriga IT's authority. Now every page is FETCHED AND VERIFIED to name the
     brand before it counts (see verification.py).
  2. Its "high-authority profile" term was 45% of the score and maxed out at
     FIVE directory listings. LinkedIn + Clutch + G2 + GoodFirms + AmbitionBox
     is table stakes for any IT services firm, not evidence of authority.
     Sources are now tiered, and no single tier can max the score.
  3. ~70% of its evidence came from branded prompts ("is Auriga IT reputable?"),
     where surfacing the brand's own profiles is guaranteed. Sources found only
     via branded prompts now count at half weight.
  4. Citing the brand's own site was a flat 20 free points. Self-publication is
     kept (it shows the content is citable) but capped in its own small bucket
     so it can never dominate.

WHAT THIS IS AND ISN'T
----------------------
This is a SAMPLE, not a census: it sees only the sources that surfaced across
one analysis run's answers, not the whole web's link graph. For a GEO product
that's arguably the relevant view -- a backlink AI engines never reach for
doesn't help AI visibility -- but it must not be presented as a true Domain
Authority. The UI labels the source accordingly.
"""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict

import httpx
from sqlmodel import Session, select

from app.models import AnalysisRun, Brand, PromptExecution, RunStatus
from app.services.authority.base import AuthorityProvider, AuthorityResult
from app.services.authority.verification import (
    ensure_pages_cached, load_page_failures, load_page_texts, url_suggests_brand,
)
from app.services.parser import mentions_name
from app.services.util import clean_domain

logger = logging.getLogger(__name__)

# ── Source tiers ─────────────────────────────────────────────────────────────
# Hand-curated: without an external authority source there is no way to derive
# a domain's standing, so this encodes the judgement that editorial coverage is
# harder to earn than a directory listing. Unlisted domains fall to "other".
EDITORIAL_DOMAINS = {
    # encyclopaedic / research / company-intelligence
    "wikipedia.org", "en.wikipedia.org", "cbinsights.com", "tracxn.com", "craft.co",
    "dnb.com", "emis.com", "crunchbase.com", "pitchbook.com", "owler.com",
    # press / industry publications
    "inc42.com", "analyticsindiamag.com", "yourstory.com", "builtin.com",
    "techcrunch.com", "forbes.com", "business-standard.com", "livemint.com",
    "economictimes.indiatimes.com", "thehindubusinessline.com", "entrepreneur.com",
    "venturebeat.com", "zdnet.com", "cio.com", "computerworld.com", "informationweek.com",
}

# Real review platforms with verified user reviews. Meaningful, but universal --
# every agency has these, so they signal existence more than distinction.
DIRECTORY_DOMAINS = {
    "clutch.co", "g2.com", "goodfirms.co", "capterra.com", "trustpilot.com",
    "softwareadvice.com", "getapp.com", "designrush.com", "sortlist.com",
}

SOCIAL_DOMAINS = {
    "linkedin.com", "in.linkedin.com", "twitter.com", "x.com", "facebook.com",
    "instagram.com", "reddit.com", "youtube.com", "github.com", "medium.com",
    "quora.com", "glassdoor.com", "glassdoor.co.in", "ambitionbox.com", "indeed.com",
}

TIER_EDITORIAL = "editorial"
TIER_DIRECTORY = "directory"
TIER_SOCIAL = "social"
TIER_OTHER = "other"
TIER_OWNED = "owned"

TIER_LABELS = {
    TIER_EDITORIAL: "Editorial, press & research",
    TIER_DIRECTORY: "Review & directory profiles",
    TIER_OTHER: "Other verified third parties",
    TIER_SOCIAL: "Social & professional",
    TIER_OWNED: "Your own site (self-published)",
}

# (weight, target) per tier. target = the count at which the tier is ~63%
# saturated on a 1-exp(-n/target) curve; it keeps climbing past that but with
# steeply diminishing returns, so nothing maxes out at a handful of listings.
#
# Weights sum to 100. Editorial dominates because third-party press is the
# hardest signal to manufacture; "owned" is deliberately small and capped --
# it was worth a flat 20 points before, which is most of why every brand
# scored ~100.
TIER_SCORING: dict[str, tuple[int, int]] = {
    TIER_EDITORIAL: (45, 5),
    TIER_DIRECTORY: (18, 5),
    TIER_OTHER: (18, 25),
    TIER_SOCIAL: (9, 3),
    TIER_OWNED: (10, 3),
}

# A source found only via a branded prompt ("what do reviews say about X?")
# is weak evidence -- you asked for it. Found via an unbranded category prompt,
# the engine volunteered it while answering a general question.
BRANDED_ONLY_MULTIPLIER = 0.5

# Independent corroboration: the same source cited by several engines is more
# likely substantive than a single-engine hit.
CORROBORATION_STEP = 0.25
CORROBORATION_CAP = 1.5

# Discount for evidence confirmed only by a brand-slug URL rather than by
# reading the page -- see verification.url_suggests_brand for why that fallback
# exists (Cloudflare-protected sites are exactly the high-value ones).
URL_VERIFIED_MULTIPLIER = 0.85


def _root(domain: str) -> str:
    """in.linkedin.com -> linkedin.com, so subdomains inherit their tier."""
    parts = (domain or "").split(".")
    return ".".join(parts[-2:]) if len(parts) > 2 else (domain or "")


def tier_for(domain: str, *, owned_domain: str) -> str:
    if domain == owned_domain:
        return TIER_OWNED
    for candidate in (domain, _root(domain)):
        if candidate in EDITORIAL_DOMAINS:
            return TIER_EDITORIAL
        if candidate in DIRECTORY_DOMAINS:
            return TIER_DIRECTORY
        if candidate in SOCIAL_DOMAINS:
            return TIER_SOCIAL
    return TIER_OTHER


def _cited(execution: PromptExecution) -> list[dict]:
    try:
        return json.loads(execution.cited_urls or "[]")
    except (json.JSONDecodeError, TypeError):
        return []


def latest_run_executions(session: Session, owned_brand_id: str) -> list[PromptExecution]:
    """Every execution of the owned brand's most recent completed AnalysisRun.

    This one corpus scores the owned brand AND all its tracked competitors --
    the prompts are category-level, so competitors surface constantly. Note the
    bias that creates: competitors are measured on the owned brand's category
    questions, i.e. "authority within the categories you compete in", not a
    neutral global benchmark.
    """
    run = session.exec(
        select(AnalysisRun)
        .where(AnalysisRun.brand_id == owned_brand_id, AnalysisRun.status == RunStatus.completed)
        .order_by(AnalysisRun.triggered_at.desc())
    ).first()
    if run is None:
        return []
    return list(session.exec(
        select(PromptExecution).where(PromptExecution.run_id == run.id)
    ).all())


def collect_evidence(session: Session, executions: list[PromptExecution], *,
                     brand_name: str, owned_domain: str) -> dict | None:
    """Verified third-party recognition for ONE brand, grouped by source tier.

    Returns None when the corpus contains no readable citations at all -- the
    caller then leaves the dimension pending rather than inventing a 0, since
    "we couldn't measure" and "you have no authority" are different claims.
    """
    # url -> {domain, platforms, unbranded}
    seen: dict[str, dict] = {}
    for e in executions:
        for c in _cited(e):
            url, domain = c.get("url", ""), c.get("domain", "")
            if not url or not domain:
                continue
            row = seen.setdefault(url, {"domain": domain, "platforms": set(), "unbranded": False})
            row["platforms"].add(e.platform)
            if not e.prompt_branded:
                row["unbranded"] = True

    if not seen:
        return None

    urls = list(seen)
    texts = load_page_texts(session, urls)
    failures = load_page_failures(session, urls)

    # Verified = the page was readable AND names this brand, OR (when the site
    # blocked our fetch) the URL itself is a brand-slug profile page.
    verified_by_domain: dict[str, dict] = {}
    rejected: list[dict] = []
    for url, meta in seen.items():
        text = texts.get(url)
        if text is not None:
            if not mentions_name(text, brand_name):
                rejected.append({"url": url, "domain": meta["domain"],
                                 "reason": f"page does not mention “{brand_name}”"})
                continue
            method = "text"
        elif url_suggests_brand(url, brand_name):
            method = "url"
        else:
            rejected.append({"url": url, "domain": meta["domain"],
                             "reason": failures.get(url, "not fetched yet")})
            continue
        d = verified_by_domain.setdefault(
            meta["domain"],
            {"domain": meta["domain"], "urls": [], "platforms": set(), "unbranded": False, "methods": set()},
        )
        d["urls"].append(url)
        d["platforms"] |= meta["platforms"]
        d["unbranded"] = d["unbranded"] or meta["unbranded"]
        d["methods"].add(method)

    buckets: dict[str, list[dict]] = defaultdict(list)
    for domain, d in verified_by_domain.items():
        tier = tier_for(domain, owned_domain=owned_domain)
        corroboration = min(1 + CORROBORATION_STEP * (len(d["platforms"]) - 1), CORROBORATION_CAP)
        discovery = 1.0 if d["unbranded"] else BRANDED_ONLY_MULTIPLIER
        # A read page is confirmation; a matching URL slug is strong inference.
        confidence = 1.0 if "text" in d["methods"] else URL_VERIFIED_MULTIPLIER
        buckets[tier].append({
            "domain": domain,
            "urls": sorted(d["urls"]),
            "platforms": sorted(d["platforms"]),
            "unbranded": d["unbranded"],
            "verifiedBy": "text" if "text" in d["methods"] else "url",
            "weight": round(corroboration * discovery * confidence, 3),
        })

    return {
        "buckets": {t: sorted(v, key=lambda r: -r["weight"]) for t, v in buckets.items()},
        "rejected": sorted(rejected, key=lambda r: r["domain"]),
        "citedUrlCount": len(seen),
        "verifiedDomainCount": len(verified_by_domain),
    }


def score_evidence(evidence: dict, *, unbranded_only: bool = False) -> tuple[int, str, list[dict]]:
    """(0-100, human summary, per-tier breakdown).

    Each tier saturates on its own curve, so no single kind of source can carry
    the score. Effective count is weight-adjusted, not a raw domain count.

    unbranded_only powers the competitor comparison. Measured on real data, the
    default (all evidence) is NOT comparable across brands: the owned brand has
    branded prompts asked about it ("what do reviews say about Auriga IT?"),
    which surface its Clutch/editorial profiles, while competitors only ever
    appear via category questions. That gave Auriga IT 40 against Accenture's
    23 -- obviously wrong. Restricting to sources found on prompts that name no
    brand puts every company on the same questions and produced a sane ranking
    (TCS 31 > Accenture 23 > ... > Auriga IT 5).

    Note this only distorts the owned brand: competitors have no branded
    prompts, so both modes give them the same number.
    """
    breakdown = []
    total = 0.0
    for tier, (weight, target) in TIER_SCORING.items():
        rows = evidence["buckets"].get(tier, [])
        if unbranded_only:
            rows = [r for r in rows if r["unbranded"]]
        effective = sum(r["weight"] for r in rows)
        points = weight * (1 - math.exp(-effective / target)) if effective else 0.0
        total += points
        breakdown.append({
            "key": tier, "label": TIER_LABELS[tier], "weight": weight, "target": target,
            "domainCount": len(rows), "effectiveCount": round(effective, 2),
            "points": round(points, 1), "domains": rows,
        })

    editorial = len(evidence["buckets"].get(TIER_EDITORIAL, []))
    directory = len(evidence["buckets"].get(TIER_DIRECTORY, []))
    summary = (
        f"{evidence['verifiedDomainCount']} verified referring domain(s) · "
        f"{editorial} editorial · {directory} review profile(s)"
    )
    return round(total), summary, breakdown


class CitationProxyProvider(AuthorityProvider):
    """Needs a DB session (and the owning brand, to locate the corpus) rather
    than an HTTP API key, so it's constructed per refresh."""

    name = "citation_proxy"

    def __init__(self, session: Session, owned_brand_id: str | None = None) -> None:
        self._session = session
        self._owned_brand_id = owned_brand_id

    def is_configured(self) -> bool:
        return True   # no key required -- that's the point

    async def fetch(self, client: httpx.AsyncClient, domains: list[str]) -> dict[str, AuthorityResult]:
        out: dict[str, AuthorityResult] = {}
        if not self._owned_brand_id:
            return {d: AuthorityResult(None, None, self.name, error="no analysis corpus") for d in domains}

        executions = latest_run_executions(self._session, self._owned_brand_id)
        if not executions:
            return {d: AuthorityResult(None, None, self.name,
                                       error="no citation data yet -- run AI Visibility first")
                    for d in domains}

        # One fetch pass for the whole corpus, shared by every brand scored
        # below -- verification is per-URL, not per-brand.
        all_urls = [c.get("url", "") for e in executions for c in _cited(e) if c.get("url")]
        await ensure_pages_cached(self._session, all_urls)

        owned = self._session.get(Brand, self._owned_brand_id)
        owned_domain = clean_domain(owned.domain) if owned else ""

        for domain in domains:
            brand = self._session.exec(select(Brand).where(Brand.domain == domain)).first()
            if brand is None:
                out[domain] = AuthorityResult(None, None, self.name, error="brand not found")
                continue
            evidence = collect_evidence(
                self._session, executions, brand_name=brand.name, owned_domain=owned_domain,
            )
            if evidence is None:
                out[domain] = AuthorityResult(None, None, self.name, error="no citation data yet")
                continue
            score, _summary, _breakdown = score_evidence(evidence)
            out[domain] = AuthorityResult(
                # No native scale of its own; raw stays None so the UI never
                # renders a bogus "x/10 Open PageRank"-style figure.
                score_raw=None, score_normalized=score, provider=self.name,
            )
        return out
