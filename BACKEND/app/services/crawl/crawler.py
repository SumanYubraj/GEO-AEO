"""
crawler.py
==========
Crawls a brand's website and saves a CrawledPage record for every page fetched.

Flow:
  1. Normalise the domain → build the homepage URL
  2. Read robots.txt (record AI-bot rules for later scoring — do NOT block ourselves)
  3. Fetch the homepage → extract all internal links
  4. Classify + prioritise the discovered links
  5. Fetch each page up to MAX_PAGES, call extractor, save to DB
  6. Update GeoAuditRun.completed_steps + crawl_status throughout

This module is called from services/geo_audit.py via FastAPI BackgroundTasks.
It uses a plain synchronous httpx.Client so it runs inside any thread/background task
without requiring an async event loop.
"""
import json
import logging
import time
import urllib.robotparser
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from sqlmodel import Session, select

from app.models import CrawledPage, GeoAuditRun, PageType, RunSignals, RunStatus
from app.services.crawl.extractor import extract
from app.services.scoring import build_scorecard
from app.services.util import clean_domain as _clean_domain

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
MAX_PAGES = 20          # maximum pages to crawl per run
REQUEST_TIMEOUT = 10.0  # seconds per request
CRAWL_DELAY = 1.0       # seconds between requests (polite crawling)
USER_AGENT = "AurigaGEOBot/1.0 (GEO audit; +https://auriga.com/bot)"
MAX_BLOG_PAGES = 3      # crawl at most this many blog/news pages

# Page-type priority order (lower index = crawled first)
_TYPE_PRIORITY = [
    PageType.homepage,
    PageType.service,
    PageType.about,
    PageType.pricing,
    PageType.blog,
    PageType.contact,
    PageType.general,
]

# URL path keywords → page type
_TYPE_PATTERNS: list[tuple[list[str], PageType]] = [
    (["about", "company", "team", "who-we-are", "our-story", "mission"],  PageType.about),
    (["blog", "news", "article", "post", "resource", "insight", "learn", "journal"], PageType.blog),
    (["pricing", "plans", "cost", "buy", "subscribe", "upgrade"],          PageType.pricing),
    (["contact", "reach", "support", "help", "get-in-touch"],              PageType.contact),
    (
        ["product", "service", "solution", "feature", "platform",
         "tool", "use-case", "how-it-works", "capabilities"],
        PageType.service,
    ),
]

# URL path keywords that indicate pages we should SKIP (low GEO value)
_SKIP_PATTERNS = [
    "privacy", "terms", "legal", "cookie", "gdpr",
    "login", "signin", "signup", "register", "account",
    "cart", "checkout", "wp-admin", "wp-login",
    "tag/", "category/", "author/",           # WordPress archive pages
    "cdn-cgi", ".min.js", ".min.css",
]

# Known AI crawler bot names (for robots.txt recording)
AI_BOTS = [
    "GPTBot", "ChatGPT-User", "Google-Extended",
    "Googlebot", "PerplexityBot", "anthropic-ai",
    "Claude-Web", "CCBot", "Bytespider", "cohere-ai",
]


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_crawl(run_id: str, domain: str, session: Session) -> None:
    """
    Main crawl function. Called inside a FastAPI BackgroundTask.

    Args:
        run_id  : GeoAuditRun.id
        domain  : cleaned domain string e.g. "acme.com"
        session : DB session (passed from the background task factory)
    """
    run = session.get(GeoAuditRun, run_id)
    if run is None:
        logger.error("run_crawl: GeoAuditRun %s not found", run_id)
        return

    _update_run(session, run, crawl_status="crawling", status=RunStatus.running)

    try:
        _crawl(run_id, domain, session, run)
    except Exception as exc:
        logger.exception("Crawl failed for run %s: %s", run_id, exc)
        _update_run(session, run, crawl_status="failed", status=RunStatus.failed)
        raise


# ---------------------------------------------------------------------------
# Core crawl logic
# ---------------------------------------------------------------------------

def _crawl(run_id: str, domain: str, session: Session, run: GeoAuditRun) -> None:
    domain = _clean_domain(domain)
    homepage_url = f"https://{domain}"

    with httpx.Client(
        follow_redirects=True,
        timeout=REQUEST_TIMEOUT,
        headers={"User-Agent": USER_AGENT},
    ) as client:

        # ── Step 1: robots.txt + llms.txt + sitemap (run-level AI-access signals) ──
        robots_rules = _fetch_robots(client, domain)
        robots_found = any(v in ("allowed", "blocked") for v in robots_rules.values())
        has_llms = _url_exists(client, f"https://{domain}/llms.txt")
        has_sitemap = _url_exists(client, f"https://{domain}/sitemap.xml")
        _save_run_signals(session, run_id, robots_rules, robots_found, has_llms, has_sitemap)

        # ── Step 2: Fetch homepage ──
        homepage_result = _fetch_page(client, homepage_url)

        if homepage_result is None:
            # Try http:// fallback if https failed
            homepage_url = f"http://{domain}"
            homepage_result = _fetch_page(client, homepage_url)

        if homepage_result is None:
            _update_run(session, run, crawl_status="failed", status=RunStatus.failed)
            return

        raw_html, final_url, status_code, load_ms = homepage_result

        # Extract signals + discover internal links from homepage
        extracted = extract(raw_html, final_url, domain)

        # Save homepage CrawledPage
        _save_page(
            session, run_id,
            url=homepage_url,
            final_url=final_url,
            page_type=PageType.homepage,
            status_code=status_code,
            load_time_ms=load_ms,
            extracted=extracted,
        )
        _increment_step(session, run)

        # ── Step 3: Classify + prioritise discovered links ──
        candidate_urls = extracted.internal_links
        queue = _build_queue(candidate_urls, domain, already_seen={final_url, homepage_url})

        # ── Step 4: Crawl queued pages ──
        blog_count = 0
        pages_crawled = 1  # homepage already done
        seen_final = {_canonical_key(final_url)}  # dedup on post-redirect final URL

        for url, page_type in queue:
            if pages_crawled >= MAX_PAGES:
                break

            # Limit blog pages to avoid crawling entire archives
            if page_type == PageType.blog:
                if blog_count >= MAX_BLOG_PAGES:
                    continue
                blog_count += 1

            time.sleep(CRAWL_DELAY)

            result = _fetch_page(client, url)
            if result is None:
                # Save a failed record so we know we tried
                _save_failed_page(session, run_id, url, page_type, error="fetch_failed")
                _increment_step(session, run)
                pages_crawled += 1
                continue

            raw_html, final_url, status_code, load_ms = result

            # Skip non-200 pages (redirects already followed by httpx)
            if status_code not in (200, 203):
                _save_failed_page(session, run_id, url, page_type,
                                  error=f"http_{status_code}")
                _increment_step(session, run)
                pages_crawled += 1
                continue

            # Skip if this URL redirected to a page we've already crawled
            final_key = _canonical_key(final_url)
            if final_key in seen_final:
                continue
            seen_final.add(final_key)

            extracted = extract(raw_html, final_url, domain)
            _save_page(
                session, run_id,
                url=url,
                final_url=final_url,
                page_type=page_type,
                status_code=status_code,
                load_time_ms=load_ms,
                extracted=extracted,
            )
            _increment_step(session, run)
            pages_crawled += 1

    # ── Step 5: Score the crawl, then mark the run complete ──
    run = session.get(GeoAuditRun, run_id)
    if run:
        pages = list(session.exec(select(CrawledPage).where(CrawledPage.run_id == run_id)).all())
        signals = session.get(RunSignals, run_id)
        card = build_scorecard(pages, signals)
        run.overall_score = card.overall
        run.grade = card.grade
        run.crawl_status = "done"
        run.total_pages_crawled = pages_crawled
        run.status = RunStatus.completed
        run.completed_at = datetime.now(timezone.utc)
        run.completed_steps = run.total_steps
        session.add(run)
        session.commit()
    logger.info("Crawl complete for run %s — %d pages crawled", run_id, pages_crawled)


# ---------------------------------------------------------------------------
# robots.txt  (record only — does not block crawl of own domain)
# ---------------------------------------------------------------------------

def _fetch_robots(client: httpx.Client, domain: str) -> dict:
    """
    Fetch and parse robots.txt. Returns a dict of {bot: "allowed"|"blocked"|"not_found"}.
    We never block ourselves — this data feeds the technical health score later.
    """
    robots_url = f"https://{domain}/robots.txt"
    rules: dict[str, str] = {}
    try:
        resp = client.get(robots_url, timeout=5.0)
        if resp.status_code == 200:
            content = resp.text
            for bot in AI_BOTS:
                rp = urllib.robotparser.RobotFileParser()
                rp.parse(content.splitlines())
                allowed = rp.can_fetch(bot, f"https://{domain}/")
                rules[bot] = "allowed" if allowed else "blocked"
        else:
            rules = {bot: "not_found" for bot in AI_BOTS}
    except Exception:
        rules = {bot: "not_found" for bot in AI_BOTS}
    return rules


# ---------------------------------------------------------------------------
# Page fetch
# ---------------------------------------------------------------------------

def _fetch_page(
    client: httpx.Client, url: str
) -> tuple[str, str, int, int] | None:
    """
    Fetch a single URL. Returns (html, final_url, status_code, load_ms) or None on error.
    """
    try:
        start = time.monotonic()
        resp = client.get(url)
        load_ms = int((time.monotonic() - start) * 1000)
        # Only process HTML content
        content_type = resp.headers.get("content-type", "")
        if "html" not in content_type and resp.status_code == 200:
            return None
        return resp.text, str(resp.url), resp.status_code, load_ms
    except httpx.TimeoutException:
        logger.warning("Timeout fetching %s", url)
        return None
    except httpx.ConnectError:
        logger.warning("Connection error fetching %s", url)
        return None
    except Exception as exc:
        logger.warning("Unexpected error fetching %s: %s", url, exc)
        return None


# ---------------------------------------------------------------------------
# Link queue builder
# ---------------------------------------------------------------------------

def _build_queue(
    urls: list[str], domain: str, already_seen: set[str]
) -> list[tuple[str, PageType]]:
    """
    Take raw internal links, classify each, deduplicate, skip junk,
    and return sorted by page-type priority.
    """
    classified: dict[str, PageType] = {}

    for url in urls:
        if url in already_seen:
            continue
        if _should_skip(url):
            continue

        page_type = _classify_url(url)
        if url not in classified:
            classified[url] = page_type
            already_seen.add(url)

    # Sort by priority
    def priority(item: tuple[str, PageType]) -> int:
        try:
            return _TYPE_PRIORITY.index(item[1])
        except ValueError:
            return len(_TYPE_PRIORITY)

    return sorted(classified.items(), key=priority)


def _classify_url(url: str) -> PageType:
    """Classify a URL into a PageType based on path keywords."""
    path = urlparse(url).path.lower()

    if path in ("", "/"):
        return PageType.homepage

    for keywords, page_type in _TYPE_PATTERNS:
        if any(kw in path for kw in keywords):
            return page_type

    return PageType.general


def _should_skip(url: str) -> bool:
    """Return True if this URL should be excluded from crawling."""
    url_lower = url.lower()
    return any(pattern in url_lower for pattern in _SKIP_PATTERNS)


# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

def _save_page(
    session: Session,
    run_id: str,
    *,
    url: str,
    final_url: str,
    page_type: PageType,
    status_code: int,
    load_time_ms: int,
    extracted,
) -> None:
    page = CrawledPage(
        run_id=run_id,
        url=url,
        final_url=final_url,
        page_type=page_type,
        status_code=status_code,
        load_time_ms=load_time_ms,
        is_https=final_url.startswith("https"),
        title=extracted.title,
        meta_desc=extracted.meta_desc,
        word_count=extracted.word_count,
        h1_count=extracted.h1_count,
        h2_count=extracted.h2_count,
        has_author=extracted.has_author,
        has_date=extracted.has_date,
        has_statistics=extracted.has_statistics,
        has_ext_links=extracted.has_ext_links,
        has_schema_org=extracted.has_schema_org,
        schema_types=json.dumps(extracted.schema_types),
        canonical_url=extracted.canonical_url,
        raw_text=extracted.raw_text,
        error=None,
    )
    session.add(page)
    session.commit()


def _save_failed_page(
    session: Session,
    run_id: str,
    url: str,
    page_type: PageType,
    error: str,
) -> None:
    page = CrawledPage(
        run_id=run_id,
        url=url,
        final_url=url,
        page_type=page_type,
        status_code=0,
        load_time_ms=0,
        is_https=url.startswith("https"),
        error=error,
    )
    session.add(page)
    session.commit()


def _increment_step(session: Session, run: GeoAuditRun) -> None:
    run.completed_steps = (run.completed_steps or 0) + 1
    session.add(run)
    session.commit()


def _update_run(
    session: Session,
    run: GeoAuditRun,
    *,
    crawl_status: str,
    status: RunStatus,
) -> None:
    run.crawl_status = crawl_status
    run.status = status
    session.add(run)
    session.commit()


def _canonical_key(url: str) -> str:
    """Normalised dedup key — ignores scheme, www., trailing slash, query, fragment.

    Two source links that redirect to the same page (e.g. /erp-solutions and
    /services/erp-solutions/) collapse to one key so the page isn't saved twice.
    """
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    path = parsed.path.rstrip("/") or "/"
    return f"{host}{path}"


def _url_exists(client: httpx.Client, url: str) -> bool:
    """True if the URL returns a 200 with a non-empty body (for llms.txt/sitemap)."""
    try:
        resp = client.get(url, timeout=5.0)
        return resp.status_code == 200 and len(resp.content) > 0
    except Exception:
        return False


def _save_run_signals(
    session: Session,
    run_id: str,
    robots_rules: dict,
    robots_found: bool,
    has_llms: bool,
    has_sitemap: bool,
) -> None:
    # robots default-allow: a bot is "allowed" unless explicitly blocked.
    allowed = sum(1 for v in robots_rules.values() if v != "blocked")
    sig = session.get(RunSignals, run_id) or RunSignals(run_id=run_id)
    sig.robots_found = robots_found
    sig.robots_summary = json.dumps(robots_rules)
    sig.ai_bots_allowed = allowed
    sig.ai_bots_total = len(robots_rules)
    sig.has_llms_txt = has_llms
    sig.has_sitemap = has_sitemap
    session.add(sig)
    session.commit()
