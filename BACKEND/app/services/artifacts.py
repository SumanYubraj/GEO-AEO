"""
services/artifacts.py
=====================
Generated "fix artifacts" — ready-to-paste code the brand can drop onto their
site to close the gaps the audit found.

Mirrors the competitor report's "Generated Fix Artifacts" section: real JSON-LD
blocks (Organization / WebSite / Article+Person / BreadcrumbList) plus a real
llms.txt built from the pages we crawled — not the placeholder existence-check
we do today.

Each artifact is only emitted when the crawl shows it's actually needed, so the
list is tailored to the site. Pure functions: input is brand + crawled pages
(+ run signals), output is plain dicts. No DB, no network.
"""
from __future__ import annotations

import json

from app.models import PageType

ORGANIZATION_TYPES = {"Organization", "LocalBusiness", "Corporation"}
ARTICLE_TYPES = {"Article", "BlogPosting", "NewsArticle"}


def _page_types_present(pages, page_type: str) -> list:
    return [p for p in pages if p.page_type == page_type and not p.error and p.status_code == 200]


def _has_type(page, wanted: set[str]) -> bool:
    try:
        return bool(set(json.loads(page.schema_types or "[]")) & wanted)
    except (json.JSONDecodeError, TypeError):
        return False


def _artifact(id_: str, title: str, description: str, language: str,
              content: str, reason: str) -> dict:
    return {
        "id": id_,
        "title": title,
        "description": description,
        "language": language,     # "json" | "text"
        "content": content,
        "reason": reason,
    }


def _organization_jsonld(brand_name: str, root_url: str) -> str:
    obj = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": brand_name,
        "url": root_url,
        "logo": "<https://your-domain.com/logo.png>",
        "sameAs": [
            "<https://www.linkedin.com/company/your-brand>",
            "<https://twitter.com/your-brand>",
            "<https://www.youtube.com/@your-brand>",
            "<https://www.crunchbase.com/organization/your-brand>",
        ],
    }
    return json.dumps(obj, indent=2)


def _website_jsonld(brand_name: str, root_url: str) -> str:
    obj = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": brand_name,
        "url": root_url,
        "potentialAction": {
            "@type": "SearchAction",
            "target": {
                "@type": "EntryPoint",
                "urlTemplate": f"{root_url}/search?q={{search_term_string}}",
            },
            "query-input": "required name=search_term_string",
        },
    }
    return json.dumps(obj, indent=2)


def _article_jsonld(root_url: str) -> str:
    obj = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": "<Article headline>",
        "description": "<One-sentence summary of the article>",
        "datePublished": "<YYYY-MM-DD>",
        "dateModified": "<YYYY-MM-DD>",
        "author": {
            "@type": "Person",
            "name": "<Author full name>",
            "url": f"{root_url}/author/<slug>",
            "sameAs": ["<https://linkedin.com/in/...>"],
        },
    }
    return json.dumps(obj, indent=2)


def _breadcrumb_jsonld(root_url: str) -> str:
    obj = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": root_url},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{root_url}/blog"},
            {"@type": "ListItem", "position": 3, "name": "<Page title>",
             "item": f"{root_url}/blog/<slug>"},
        ],
    }
    return json.dumps(obj, indent=2)


def _llms_txt(brand_name: str, root_url: str, pages) -> str:
    ok = [p for p in pages if not p.error and p.status_code == 200]
    homepage = next((p for p in ok if p.page_type == PageType.homepage), None)
    tagline = (homepage.meta_desc if homepage and homepage.meta_desc
               else (homepage.title if homepage else brand_name))

    lines = [f"# {brand_name}", f"> {tagline}".strip(), ""]

    # Group key pages by section, skip the homepage itself.
    sections: list[tuple[str, str]] = []
    for p in ok:
        if p is homepage:
            continue
        label = (p.title or p.final_url).strip()
        desc = (p.meta_desc or "").strip()
        url = p.final_url or p.url
        entry = f"- [{label}]({url})"
        if desc:
            entry += f": {desc}"
        sections.append((p.page_type, entry))

    if sections:
        lines.append("## Key Pages")
        for _ptype, entry in sections:
            lines.append(entry)
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def build_artifacts(brand_name: str, domain: str, pages, signals=None) -> list[dict]:
    """
    Return the list of fix artifacts this site needs, tailored to the crawl.

    Args:
        brand_name : human brand name (Brand.name)
        domain     : cleaned domain e.g. "acme.com"
        pages      : CrawledPage rows
        signals    : optional RunSignals (for llms.txt gap)
    """
    domain = domain.strip().lower().rstrip("/")
    for pfx in ("https://", "http://", "www."):
        if domain.startswith(pfx):
            domain = domain[len(pfx):]
    root_url = f"https://{domain}"

    artifacts: list[dict] = []

    homepages = _page_types_present(pages, PageType.homepage)
    blogs = _page_types_present(pages, PageType.blog)
    non_home = [p for p in pages
                if p.page_type != PageType.homepage and not p.error and p.status_code == 200]

    # 1. Organization JSON-LD — if the homepage lacks Organization schema.
    if not homepages or not any(_has_type(p, ORGANIZATION_TYPES) for p in homepages):
        artifacts.append(_artifact(
            "organization-jsonld",
            "Organization JSON-LD",
            "Paste into the homepage <head>. Replace placeholders with real values; "
            "the sameAs links are what AI engines read to confirm brand identity.",
            "json",
            _organization_jsonld(brand_name, root_url),
            "Homepage is missing Organization schema — AI engines have to guess who you are.",
        ))

    # 2. WebSite + SearchAction — if the homepage lacks WebSite schema.
    if not homepages or not any(_has_type(p, {"WebSite"}) for p in homepages):
        artifacts.append(_artifact(
            "website-jsonld",
            "WebSite + SearchAction JSON-LD",
            "Add to the homepage. Signals structured internal navigation to AI engines; "
            "update urlTemplate to match your real search URL.",
            "json",
            _website_jsonld(brand_name, root_url),
            "Homepage is missing WebSite schema.",
        ))

    # 3. Article + Person — if any blog page lacks Article schema or an author.
    if blogs and any(not _has_type(p, ARTICLE_TYPES) or not p.has_author for p in blogs):
        artifacts.append(_artifact(
            "article-jsonld",
            "Article + Person JSON-LD (template)",
            "Add to every blog/news post. The Person sub-object is what gives the "
            "article its E-E-A-T signal — keep author URL and sameAs populated.",
            "json",
            _article_jsonld(root_url),
            "Blog posts are missing Article schema and/or a named author.",
        ))

    # 4. BreadcrumbList — if no non-home page has it.
    if non_home and not any(_has_type(p, {"BreadcrumbList"}) for p in non_home):
        artifacts.append(_artifact(
            "breadcrumb-jsonld",
            "BreadcrumbList JSON-LD (template)",
            "Apply to every non-home page using the page's URL hierarchy. Update the "
            "name/item values to match real titles.",
            "json",
            _breadcrumb_jsonld(root_url),
            "No page exposes a BreadcrumbList — AI engines can't infer site structure.",
        ))

    # 5. llms.txt — always generate a real one (replaces our placeholder check).
    has_llms = bool(signals and signals.has_llms_txt)
    artifacts.append(_artifact(
        "llms-txt",
        "llms.txt",
        "Top-level navigation file for AI agents. Save at the site root as /llms.txt.",
        "text",
        _llms_txt(brand_name, root_url, pages),
        ("Your /llms.txt looks like a placeholder — replace it with this generated one."
         if has_llms else
         "No /llms.txt published — this generated file tells AI agents what matters."),
    ))

    return artifacts
