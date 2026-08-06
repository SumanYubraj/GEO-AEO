"""
services/authority/verification.py
===================================
Fetches the third-party pages AI engines cited, so the Brand Authority proxy
can check whether each one *actually names the brand* before counting it as
recognition.

This is the step that makes citation-derived authority trustworthy. Without
it, any domain that merely appeared in an answer counted -- which is how
aurigaspa.com (an unrelated Italian company), aurtech.com and auriga.com all
ended up as evidence of Auriga IT's authority.

Deliberately NOT the GEO Audit crawler: that one walks a whole site extracting
schema/robots/technical signals. This fetches exactly the URLs already cited,
one page each, and keeps only the body text.

Every page is cached permanently in CitedPageCache. Articles don't materially
change, so later refreshes only pay for URLs never seen before -- and the
stored text can be re-scanned for free when a new competitor is added.
"""
from __future__ import annotations

import asyncio
import logging
import re

import httpx
from bs4 import BeautifulSoup
from sqlmodel import Session, select

from app.config import settings
from app.models import CitedPageCache
from app.services.util import clean_domain

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": (
        "AurigaGEO-VerifyBot/1.0 (+brand-mention verification; "
        "fetches only pages already cited publicly by AI search engines)"
    ),
}

# Content we can't usefully scan for a brand name.
_SKIP_SUFFIXES = (".pdf", ".zip", ".mp4", ".mp3", ".jpg", ".jpeg", ".png", ".gif", ".svg")


def page_text_from_html(html: str) -> str:
    """Full body text, scripts/styles stripped, whitespace collapsed.

    Intentionally not reusing crawl/extractor.py's extract(): that caps
    raw_text at 3000 chars, which is far too short here -- the pages that
    matter most are long "Top 50 companies" listicles where the brand can sit
    near the bottom, and truncating would report a false "doesn't mention you".
    """
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    return " ".join(soup.get_text(" ").split())[: settings.AUTHORITY_PAGE_TEXT_CAP]


async def _fetch_one(client: httpx.AsyncClient, url: str, sem: asyncio.Semaphore) -> CitedPageCache:
    domain = clean_domain(httpx.URL(url).host or "")
    if url.lower().rsplit("?", 1)[0].endswith(_SKIP_SUFFIXES):
        return CitedPageCache(url=url, domain=domain, status="failed", error="unsupported content type")
    try:
        async with sem:
            resp = await client.get(url)
        if resp.status_code != 200:
            return CitedPageCache(url=url, domain=domain, status="failed", error=f"HTTP {resp.status_code}")
        if "html" not in resp.headers.get("content-type", ""):
            return CitedPageCache(url=url, domain=domain, status="failed", error="not HTML")
        return CitedPageCache(url=url, domain=domain, status="ok", text=page_text_from_html(resp.text))
    except Exception as exc:  # noqa: BLE001 -- a page we can't read is "unverified", never a run failure
        return CitedPageCache(url=url, domain=domain, status="failed", error=str(exc)[:200])


async def ensure_pages_cached(session: Session, urls: list[str]) -> None:
    """Fetch + store any URL we haven't already tried. Never raises."""
    unique = list(dict.fromkeys(u for u in urls if u.startswith(("http://", "https://"))))
    if not unique:
        return

    known = set(session.exec(
        select(CitedPageCache.url).where(CitedPageCache.url.in_(unique))
    ).all()) if unique else set()
    todo = [u for u in unique if u not in known]
    if not todo:
        return

    if len(todo) > settings.AUTHORITY_VERIFY_MAX_PAGES:
        # Surfaced rather than silently truncated: the dropped pages simply
        # stay unverified this round and get picked up on the next refresh.
        logger.warning(
            "authority verification: %d new cited pages, capping at %d this refresh",
            len(todo), settings.AUTHORITY_VERIFY_MAX_PAGES,
        )
        todo = todo[: settings.AUTHORITY_VERIFY_MAX_PAGES]

    sem = asyncio.Semaphore(settings.AUTHORITY_VERIFY_CONCURRENCY)
    async with httpx.AsyncClient(
        timeout=settings.AUTHORITY_VERIFY_TIMEOUT, follow_redirects=True, headers=_HEADERS,
    ) as client:
        rows = await asyncio.gather(*(_fetch_one(client, u, sem) for u in todo))

    for row in rows:
        session.add(row)
    session.commit()
    ok = sum(1 for r in rows if r.status == "ok")
    logger.info("authority verification: fetched %d pages (%d readable)", len(rows), ok)


def load_page_texts(session: Session, urls: list[str]) -> dict[str, str]:
    """{url: body text} for successfully-fetched pages only. A URL missing from
    the result is unverified -- either never fetched or the fetch failed -- and
    callers must treat it as "not evidence" rather than guessing."""
    unique = list(dict.fromkeys(urls))
    if not unique:
        return {}
    rows = session.exec(
        select(CitedPageCache).where(CitedPageCache.url.in_(unique), CitedPageCache.status == "ok")
    ).all()
    return {r.url: r.text for r in rows}


# ── URL-slug fallback ────────────────────────────────────────────────────────
# Measured on real data: 74 of 101 fetch failures were HTTP 403, concentrated on
# Cloudflare-protected sites -- clutch.co (13), designrush.com (6), goodfirms.co
# (4), en.wikipedia.org (3), g2.com. Those are precisely the highest-value
# sources, while low-value SEO listicle farms let us in freely. Counting only
# text-verified pages therefore INVERTED the tier weighting it was meant to
# enforce.
#
# We don't evade bot protection. Instead we exploit the fact that the blocked
# sources are overwhelmingly slug-based profile pages that identify their
# subject in the URL itself: clutch.co/profile/auriga-it. That's weaker evidence
# than reading the page, so it's tracked separately and counts at a discount.
MIN_SLUG_LEN = 5   # "tcs" is too short to match safely; such brands stay fetch-only


def brand_slugs(brand_name: str) -> list[str]:
    """URL-shaped forms of a brand name: "Auriga IT" -> auriga-it, aurigait."""
    lowered = "".join(ch if ch.isalnum() else " " for ch in brand_name.lower()).split()
    if not lowered:
        return []
    hyphen, compact = "-".join(lowered), "".join(lowered)
    return [s for s in dict.fromkeys([hyphen, compact]) if len(s) >= MIN_SLUG_LEN]


def url_suggests_brand(url: str, brand_name: str) -> bool:
    """True if the URL contains the brand slug as a delimited token, so
    "aurigaitaly.com" can't match "aurigait"."""
    target = url.lower()
    for slug in brand_slugs(brand_name):
        for match in re.finditer(re.escape(slug), target):
            before = target[match.start() - 1] if match.start() else "/"
            after = target[match.end()] if match.end() < len(target) else "/"
            if not before.isalnum() and not after.isalnum():
                return True
    return False


def load_page_failures(session: Session, urls: list[str]) -> dict[str, str]:
    """{url: reason} for pages we tried and couldn't read -- shown in the UI so
    a low score is auditable rather than mysterious."""
    unique = list(dict.fromkeys(urls))
    if not unique:
        return {}
    rows = session.exec(
        select(CitedPageCache).where(CitedPageCache.url.in_(unique), CitedPageCache.status == "failed")
    ).all()
    return {r.url: (r.error or "unreadable") for r in rows}
