"""
extractor.py
============
Pure-function HTML signal extractor.
Input : raw HTML string + the brand's domain (for link classification)
Output: ExtractedPage dataclass — every signal CrawledPage needs.

No I/O here — all network calls live in crawler.py.
This makes the extractor unit-testable without touching the network.
"""
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Output dataclass
# ---------------------------------------------------------------------------

@dataclass
class ExtractedPage:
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
    schema_types: list[str] = field(default_factory=list)
    canonical_url: str | None = None
    raw_text: str = ""                   # first 3000 chars of body text
    internal_links: list[str] = field(default_factory=list)  # discovered hrefs


# ---------------------------------------------------------------------------
# Noise tags we remove before extracting body text
# ---------------------------------------------------------------------------
_NOISE_TAGS = [
    "nav", "footer", "header", "aside", "script",
    "style", "noscript", "form", "iframe", "svg",
    "button", "figure",
]

# ---------------------------------------------------------------------------
# Patterns for statistics detection (GEO research: +30-40% visibility)
# ---------------------------------------------------------------------------
_STAT_RE = re.compile(
    r"\d+\.?\d*\s*%"                     # 40%  /  3.5%
    r"|\d{1,3}(?:,\d{3})+"              # 1,000,000
    r"|\d+\s*(?:million|billion|thousand|k\b)"
    r"|(?:study|research|survey|report|data)\s+(?:found|shows?|reveals?|indicates?)"
    r"|according\s+to"
    r"|statistics?\s+show",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Patterns for author detection
# ---------------------------------------------------------------------------
_AUTHOR_CLASS_RE = re.compile(r"\b(?:author|byline|writer|contributor)\b", re.IGNORECASE)

# ---------------------------------------------------------------------------
# Patterns for date detection
# ---------------------------------------------------------------------------
_DATE_CLASS_RE = re.compile(r"\b(?:date|published|posted|updated|modified)\b", re.IGNORECASE)

# Matches common date formats: "June 12, 2025" / "2025-06-12" / "12/06/2025"
_DATE_TEXT_RE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?"
    r"|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\s+\d{1,2},?\s+\d{4}\b"
    r"|\b\d{4}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}/\d{1,2}/\d{4}\b",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Main extraction function
# ---------------------------------------------------------------------------

def extract(html: str, base_url: str, brand_domain: str) -> ExtractedPage:
    """
    Extract all GEO-relevant signals from a raw HTML page.

    Args:
        html         : raw HTML string from the HTTP response
        base_url     : the URL this HTML was fetched from (for resolving relative links)
        brand_domain : brand's root domain e.g. "acme.com" (for link classification)

    Returns:
        ExtractedPage with all signals populated.
    """
    soup = BeautifulSoup(html, "lxml")
    result = ExtractedPage()

    # ------------------------------------------------------------------
    # 1. Title
    # ------------------------------------------------------------------
    title_tag = soup.find("title")
    result.title = title_tag.get_text(strip=True)[:255] if title_tag else ""

    # ------------------------------------------------------------------
    # 2. Meta description
    # ------------------------------------------------------------------
    meta = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
    if meta and meta.get("content"):
        result.meta_desc = meta["content"][:500]

    # ------------------------------------------------------------------
    # 3. Canonical URL
    # ------------------------------------------------------------------
    canonical = soup.find("link", rel=re.compile(r"canonical", re.I))
    if canonical and canonical.get("href"):
        result.canonical_url = urljoin(base_url, canonical["href"])

    # ------------------------------------------------------------------
    # 4. Schema.org JSON-LD  (manual parse — no extruct needed yet)
    # ------------------------------------------------------------------
    schema_types: list[str] = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            raw = script.string or script.get_text()
            data = json.loads(raw)
            _collect_schema_types(data, schema_types)
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    result.schema_types = schema_types
    result.has_schema_org = len(schema_types) > 0

    # ------------------------------------------------------------------
    # 5. Author + date detection  (BEFORE noise stripping — uses full DOM)
    # ------------------------------------------------------------------
    result.has_author = _detect_author(soup, schema_types)
    result.has_date = _detect_date(soup)

    # ------------------------------------------------------------------
    # 6. Strip noise before text/link extraction
    # ------------------------------------------------------------------
    for tag in soup(_NOISE_TAGS):
        tag.decompose()

    # ------------------------------------------------------------------
    # 7. Internal link discovery
    # ------------------------------------------------------------------
    result.internal_links = _collect_internal_links(soup, base_url, brand_domain)

    # ------------------------------------------------------------------
    # 8. External links signal
    # ------------------------------------------------------------------
    result.has_ext_links = _has_external_links(soup, brand_domain)

    # ------------------------------------------------------------------
    # 9. Heading counts
    # ------------------------------------------------------------------
    result.h1_count = len(soup.find_all("h1"))
    result.h2_count = len(soup.find_all("h2"))

    # ------------------------------------------------------------------
    # 10. Main body text (word count + statistics + raw_text)
    # ------------------------------------------------------------------
    body_text = soup.get_text(separator=" ", strip=True)
    body_text = re.sub(r"\s+", " ", body_text).strip()

    result.word_count = len(body_text.split())
    result.has_statistics = bool(_STAT_RE.search(body_text))
    result.raw_text = body_text[:3000]

    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _collect_schema_types(data: object, out: list[str]) -> None:
    """Recursively collect @type values from a JSON-LD blob."""
    if isinstance(data, dict):
        t = data.get("@type")
        if isinstance(t, str) and t:
            out.append(t)
        elif isinstance(t, list):
            out.extend(x for x in t if isinstance(x, str) and x)
        # recurse into nested objects
        for v in data.values():
            if isinstance(v, (dict, list)):
                _collect_schema_types(v, out)
    elif isinstance(data, list):
        for item in data:
            _collect_schema_types(item, out)


def _normalise_domain(domain: str) -> str:
    """Strip www. and trailing slashes for comparison."""
    d = domain.lower().strip().lstrip("www.").rstrip("/")
    return d


def _collect_internal_links(
    soup: BeautifulSoup, base_url: str, brand_domain: str
) -> list[str]:
    """Return deduplicated list of internal href URLs found on the page."""
    brand_root = _normalise_domain(brand_domain)
    seen: set[str] = set()
    links: list[str] = []

    for tag in soup.find_all("a", href=True):
        href: str = tag["href"].strip()

        # skip anchors, mailto, tel, javascript
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        # skip non-HTML resources
        if re.search(r"\.(pdf|jpg|jpeg|png|gif|svg|zip|xml|css|js|woff2?)(\?|$)", href, re.I):
            continue

        # resolve relative URLs
        full = urljoin(base_url, href)
        parsed = urlparse(full)

        # keep only http/https
        if parsed.scheme not in ("http", "https"):
            continue

        # keep only same domain (strip www.)
        link_domain = _normalise_domain(parsed.netloc)
        if brand_root not in link_domain and link_domain not in brand_root:
            continue

        # normalise: remove fragment, trailing slash
        clean = parsed._replace(fragment="").geturl().rstrip("/")

        if clean and clean not in seen:
            seen.add(clean)
            links.append(clean)

    return links


def _has_external_links(soup: BeautifulSoup, brand_domain: str) -> bool:
    """Return True if the page links out to at least one external domain."""
    brand_root = _normalise_domain(brand_domain)
    for tag in soup.find_all("a", href=True):
        href: str = tag["href"].strip()
        parsed = urlparse(href)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            link_domain = _normalise_domain(parsed.netloc)
            if brand_root not in link_domain and link_domain not in brand_root:
                return True
    return False


def _detect_author(soup: BeautifulSoup, schema_types: list[str]) -> bool:
    """Detect named authorship via multiple signals."""
    # JSON-LD has an author
    if any(t in ("Person", "Article", "BlogPosting", "NewsArticle") for t in schema_types):
        # Check if any script tag has an "author" key
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or script.get_text())
                if isinstance(data, dict) and data.get("author"):
                    return True
                if isinstance(data, list):
                    if any(isinstance(i, dict) and i.get("author") for i in data):
                        return True
            except (json.JSONDecodeError, TypeError):
                pass

    # rel="author" link
    if soup.find("a", rel=re.compile(r"author", re.I)):
        return True

    # itemprop="author"
    if soup.find(attrs={"itemprop": re.compile(r"author", re.I)}):
        return True

    # class matching author/byline patterns
    for tag in soup.find_all(class_=_AUTHOR_CLASS_RE):
        if tag.get_text(strip=True):
            return True

    return False


def _detect_date(soup: BeautifulSoup) -> bool:
    """Detect a publication or modification date via multiple signals."""
    # <time> element
    if soup.find("time"):
        return True

    # itemprop datePublished/dateModified
    if soup.find(attrs={"itemprop": re.compile(r"date", re.I)}):
        return True

    # class matching date patterns
    for tag in soup.find_all(class_=_DATE_CLASS_RE):
        text = tag.get_text(strip=True)
        if _DATE_TEXT_RE.search(text):
            return True

    # datetime attribute
    if soup.find(attrs={"datetime": True}):
        return True

    return False
