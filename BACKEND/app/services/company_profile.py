"""
services/company_profile.py
============================
One-paragraph summary of what an owned brand actually does -- built once (or
on demand) from a handful of pages on its own site, and cached as a
CompanyProfile row.

This is deliberately NOT the GEO Audit crawler: that one visits ~20 pages and
extracts schema/robots/technical signals for scoring, which is far more than
this needs and would make onboarding wait on a full audit. This fetches just
COMPANY_PROFILE_MAX_PAGES likely-informative pages with a plain sync httpx
call (same client pattern as crawl/crawler.py) and reuses crawl/extractor.py's
HTML -> text extraction, since that part is identical to what the real
crawler already does.

The summary produced here has exactly one consumer: services/citation_judge.py,
as grounding context for judging whether a name-match is a genuine, on-topic
citation. It is never used to write the brand's tracked prompts -- those stay
user-authored in the Topics & Prompts editor.
"""
from __future__ import annotations

import json
import logging

import httpx
from sqlmodel import Session

from app.config import settings
from app.models import Brand, CompanyProfile
from app.services.crawl.extractor import extract
from app.services.util import clean_domain

logger = logging.getLogger(__name__)

_URL = "https://openrouter.ai/api/v1/chat/completions"
_TIMEOUT = 8.0

# Tried in order until COMPANY_PROFILE_MAX_PAGES pages have loaded successfully.
# Home page first (always exists), then the pages most likely to describe what
# the company does rather than how to buy or contact it.
_CANDIDATE_PATHS = [
    "/", "/about", "/about-us", "/company", "/services", "/products", "/solutions",
]

_SUMMARY_PROMPT = (
    "You are building a short reference profile of a company from its own website "
    "text, to help a downstream system recognise genuine mentions of this company "
    "later.\n\n"
    "Company name: {brand_name}\nWebsite: {domain}\n\n"
    "Page content:\n{pages_text}\n\n"
    "Write a plain-text summary (120-180 words) covering: what the company sells or "
    "does, who its customers/industries are, and anything distinctive (specialisms, "
    "geography, notable clients). Do not use marketing superlatives without "
    "substance -- state facts you can see in the text. "
    "Reply with ONLY the summary paragraph, no heading, no JSON."
)


def _fetch_text(client: httpx.Client, domain: str, path: str) -> tuple[str, str] | None:
    """(title, body_text) for one page, or None if it didn't load as HTML."""
    url = f"https://{domain}{path}"
    try:
        resp = client.get(url)
        if resp.status_code != 200 or "html" not in resp.headers.get("content-type", ""):
            return None
        page = extract(resp.text, str(resp.url), domain)
        if page.word_count < 30:
            return None  # too thin to be informative (nav-only page, redirect stub, etc.)
        return page.title, page.raw_text
    except httpx.HTTPError:
        return None


def _crawl_key_pages(domain: str) -> list[tuple[str, str, str]]:
    """[(path, title, text), ...] for up to COMPANY_PROFILE_MAX_PAGES pages."""
    found: list[tuple[str, str, str]] = []
    with httpx.Client(timeout=_TIMEOUT, follow_redirects=True,
                      headers={"User-Agent": "AurigaGEO-ProfileBot/1.0"}) as client:
        for path in _CANDIDATE_PATHS:
            if len(found) >= settings.COMPANY_PROFILE_MAX_PAGES:
                break
            result = _fetch_text(client, domain, path)
            if result:
                found.append((path, result[0], result[1]))
    return found


async def _summarize(client: httpx.AsyncClient, *, brand_name: str, domain: str,
                     pages: list[tuple[str, str, str]]) -> str | None:
    if not settings.OPENROUTER_API_KEY:
        return None
    pages_text = "\n\n".join(f"--- {title or path} ---\n{text[:1500]}" for path, title, text in pages)
    try:
        resp = await client.post(
            _URL,
            headers={
                "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://airpulse.local",
                "X-Title": "Auriga GEO",
            },
            json={
                "model": settings.OPENROUTER_MODEL_PROFILE,
                "max_tokens": 320,
                "temperature": 0.2,
                "messages": [{
                    "role": "user",
                    "content": _SUMMARY_PROMPT.format(
                        brand_name=brand_name, domain=domain, pages_text=pages_text[:6000],
                    ),
                }],
            },
        )
        resp.raise_for_status()
        text = (resp.json()["choices"][0]["message"]["content"] or "").strip()
        return text or None
    except Exception as exc:  # noqa: BLE001 -- profile generation is best-effort, never fails the caller
        logger.warning("company profile summarize failed for %s: %s", domain, exc)
        return None


_FALLBACK_SUMMARY = (
    "{brand_name} ({domain}). No page content could be read from this site "
    "(crawl blocked, unreachable, or too thin) -- this is a placeholder profile "
    "based on the name and domain only. Regenerate once the site is reachable."
)


async def build_company_profile(session: Session, brand: Brand) -> CompanyProfile:
    """Crawls a few key pages, summarizes them, and stores the result. Falls
    back to a minimal placeholder (never raises) if the site can't be read --
    the judge can still run, it just has weaker grounding until this is
    regenerated."""
    domain = clean_domain(brand.domain)
    pages = _crawl_key_pages(domain)

    summary: str | None = None
    is_fallback = True
    if pages:
        async with httpx.AsyncClient(timeout=15.0) as client:
            summary = await _summarize(client, brand_name=brand.name, domain=domain, pages=pages)
        is_fallback = summary is None

    if summary is None:
        summary = _FALLBACK_SUMMARY.format(brand_name=brand.name, domain=domain)

    existing = session.get(CompanyProfile, brand.id)
    if existing is not None:
        existing.summary = summary
        existing.source_urls = json.dumps([f"https://{domain}{p}" for p, _, _ in pages])
        existing.is_fallback = is_fallback
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    profile = CompanyProfile(
        brand_id=brand.id, summary=summary,
        source_urls=json.dumps([f"https://{domain}{p}" for p, _, _ in pages]),
        is_fallback=is_fallback,
    )
    session.add(profile)
    session.commit()
    session.refresh(profile)
    return profile


def get_company_profile(session: Session, brand_id: str) -> CompanyProfile | None:
    return session.get(CompanyProfile, brand_id)
