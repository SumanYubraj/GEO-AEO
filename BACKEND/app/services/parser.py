"""
services/parser.py
===================
Turns a raw AI-engine response (services/engines/*) into a structured result:
  - mention detection (mentioned / competitors_only / not_mentioned / error)
  - cited-URL extraction + classification (owned / competitor / earned / social)

No network here -- pure function over text, fully unit-testable like scoring.py.
Sentiment is deliberately NOT computed here -- see services/sentiment.py; keeping
it separate means this module never depends on the Beta flag.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from app.services.engines.base import RawResponse
from app.services.util import clean_domain

_URL_RE = re.compile(r"https?://[^\s)\]}>\"']+")
_SOCIAL_DOMAINS = {
    "twitter.com", "x.com", "linkedin.com", "reddit.com",
    "youtube.com", "facebook.com", "instagram.com",
}
_VIDEO_DOMAINS = {"youtube.com", "vimeo.com"}
_PRIMARY_MENTION_WINDOW = 100  # chars


@dataclass
class CitedUrl:
    url: str
    domain: str
    type: str                        # website | video | social_post | document | blog | news
    citation_category: str           # owned | competitor | earned | social
    is_primary_mention: bool = False


@dataclass
class ParsedExecution:
    status: str                      # mentioned | competitors_only | not_mentioned | error
    mentioned_brands: list[str] = field(default_factory=list)       # owned brand name(s) found
    mentioned_competitors: list[str] = field(default_factory=list)  # tracked competitor name(s) found
    cited_urls: list[CitedUrl] = field(default_factory=list)


def _strip_trailing_punct(url: str) -> str:
    return url.rstrip(").,;:!?\"'”’")


def _classify_type(url: str, domain: str) -> str:
    path = urlparse(url).path.lower()
    if domain in _VIDEO_DOMAINS:
        return "video"
    if domain in _SOCIAL_DOMAINS:
        return "social_post"
    if path.endswith(".pdf"):
        return "document"
    if "/blog/" in path:
        return "blog"
    if "/news/" in path:
        return "news"
    return "website"


def _classify_category(domain: str, *, owned_domain: str, competitor_domains: set[str]) -> str:
    if domain == owned_domain:
        return "owned"
    if domain in competitor_domains:
        return "competitor"
    if domain in _SOCIAL_DOMAINS:
        return "social"
    return "earned"


def extract_cited_urls(
    text: str, *, owned_domain: str, competitor_domains: list[str],
) -> list[CitedUrl]:
    comp = set(competitor_domains)
    seen: set[str] = set()
    out: list[CitedUrl] = []

    for m in _URL_RE.finditer(text):
        url = _strip_trailing_punct(m.group(0))
        domain = clean_domain(urlparse(url).netloc)
        if not domain or domain in seen:
            continue
        seen.add(domain)
        out.append(CitedUrl(
            url=url,
            domain=domain,
            type=_classify_type(url, domain),
            citation_category=_classify_category(
                domain, owned_domain=owned_domain, competitor_domains=comp,
            ),
        ))
    return out


def _name_pattern(name: str) -> re.Pattern:
    return re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.IGNORECASE)


def mentions_name(text: str, name: str) -> bool:
    """Whole-word, case-insensitive name match.

    Also used to classify a *prompt* as branded: "What is Acme?" forces the
    answer to say "Acme", so such prompts can't measure visibility.
    """
    return bool(_name_pattern(name).search(text))


def detect_mentions(
    text: str, *, brand_names: list[str], competitor_names: list[str],
) -> tuple[str, list[str], list[str]]:
    """Returns (status, mentioned_brand_names, mentioned_competitor_names).

    Competitor names are always checked (not just when the owned brand is
    absent) so callers building share-of-voice / competitor-matrix metrics
    have the full picture, not just the owned-brand-centric status."""
    mentioned = [n for n in brand_names if _name_pattern(n).search(text)]
    mentioned_competitors = [n for n in competitor_names if _name_pattern(n).search(text)]
    if mentioned:
        status = "mentioned"
    elif mentioned_competitors:
        status = "competitors_only"
    else:
        status = "not_mentioned"
    return status, mentioned, mentioned_competitors


def parse_response(
    resp: RawResponse,
    *,
    brand_name: str,
    owned_domain: str,
    competitor_names: list[str],
    competitor_domains: list[str],
) -> ParsedExecution:
    if resp.error:
        return ParsedExecution(status="error")

    status, mentioned, mentioned_competitors = detect_mentions(
        resp.text, brand_names=[brand_name], competitor_names=competitor_names,
    )
    cited = extract_cited_urls(
        resp.text, owned_domain=owned_domain, competitor_domains=competitor_domains,
    )

    # Primary-mention heuristic: a cited URL is "primary" if it sits within
    # _PRIMARY_MENTION_WINDOW chars of ANY occurrence of the brand name -- i.e.
    # the citation backs a statement about the brand, rather than appearing in
    # a trailing sources list.
    #
    # Anchoring on the *first* occurrence only (as this did originally) scored
    # zero primary mentions across every answer we have: engines name the brand
    # in the opening sentence and put URLs several hundred characters later.
    # Measured over 201 real cited URLs, nearest-occurrence yields ~4.5%, which
    # is the rare-but-present signal the Citation tab's Primary column expects.
    anchors = [m.start() for m in _name_pattern(brand_name).finditer(resp.text)]
    if anchors:
        for c in cited:
            pos = resp.text.find(c.url)
            if pos != -1 and min(abs(pos - a) for a in anchors) <= _PRIMARY_MENTION_WINDOW:
                c.is_primary_mention = True

    return ParsedExecution(
        status=status, mentioned_brands=mentioned,
        mentioned_competitors=mentioned_competitors, cited_urls=cited,
    )
