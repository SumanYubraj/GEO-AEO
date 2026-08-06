"""
services/duplicates.py
======================
Near-duplicate content detection across a crawl.

Why it matters for GEO: when several pages carry near-identical copy, AI engines
can't tell which one to cite — they may pick none, or split authority across
all of them. The competitor's report flags "two pages have nearly identical
content"; this module reproduces that.

Approach: word-level shingling (k-grams) + Jaccard similarity, then single-link
clustering. We only have the first ~3000 chars of body text per page (raw_text),
which is plenty to catch boilerplate/duplicate pages. Crawls are capped at ~20
pages so the O(n^2) pairwise compare is trivially cheap.

Pure functions only — input is CrawledPage-shaped objects, output is plain
dataclasses. No DB, no network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

SHINGLE_K = 5            # words per shingle
SIMILARITY_THRESHOLD = 0.80   # Jaccard ≥ this ⇒ "near-identical"
MIN_WORDS = 50           # ignore pages too thin to judge

_WORD_RE = re.compile(r"\w+")


@dataclass
class DuplicateMember:
    page_id: str
    url: str
    title: str


@dataclass
class DuplicateCluster:
    similarity: int                  # max pairwise similarity in the cluster, 0-100
    pages: list[DuplicateMember] = field(default_factory=list)


def _shingles(text: str, k: int = SHINGLE_K) -> set[str]:
    words = _WORD_RE.findall(text.lower())
    if len(words) < k:
        return {" ".join(words)} if words else set()
    return {" ".join(words[i:i + k]) for i in range(len(words) - k + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def find_duplicates(pages) -> list[DuplicateCluster]:
    """
    Return clusters of pages whose body text is near-identical.

    Args:
        pages: CrawledPage-shaped objects (need id, final_url/url, title,
               raw_text, word_count, status_code, error).
    """
    ok = [
        p for p in pages
        if not p.error and p.status_code == 200 and p.word_count >= MIN_WORDS
    ]
    if len(ok) < 2:
        return []

    shingle_sets = {p.id: _shingles(p.raw_text or "") for p in ok}

    # Union-find for single-link clustering.
    parent: dict[str, str] = {p.id: p.id for p in ok}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: str, y: str) -> None:
        parent[find(x)] = find(y)

    # Track the strongest similarity seen inside each emerging cluster.
    best_sim: dict[str, float] = {}

    for i in range(len(ok)):
        for j in range(i + 1, len(ok)):
            a, b = ok[i], ok[j]
            sim = _jaccard(shingle_sets[a.id], shingle_sets[b.id])
            if sim >= SIMILARITY_THRESHOLD:
                union(a.id, b.id)
                root = find(a.id)
                best_sim[root] = max(best_sim.get(root, 0.0), sim)

    # Gather clusters of size ≥ 2.
    by_root: dict[str, list] = {}
    for p in ok:
        by_root.setdefault(find(p.id), []).append(p)

    clusters: list[DuplicateCluster] = []
    for root, members in by_root.items():
        if len(members) < 2:
            continue
        sim = round(best_sim.get(root, 0.0) * 100)
        clusters.append(DuplicateCluster(
            similarity=sim,
            pages=[
                DuplicateMember(
                    page_id=m.id,
                    url=m.final_url or m.url,
                    title=m.title or m.url,
                )
                for m in members
            ],
        ))

    clusters.sort(key=lambda c: -c.similarity)
    return clusters


def duplicates_dict(pages) -> list[dict]:
    """camelCase JSON for the frontend."""
    return [
        {
            "similarity": c.similarity,
            "pages": [
                {"pageId": m.page_id, "url": m.url, "title": m.title}
                for m in c.pages
            ],
        }
        for c in find_duplicates(pages)
    ]
