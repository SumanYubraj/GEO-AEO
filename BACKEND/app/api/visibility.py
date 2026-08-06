"""
api/visibility.py
==================
Module A (AI Visibility) read + prompt-management endpoints -- see build spec
§7 "Visibility (Module A)". Backed by services/visibility.py; all responses
are plain camelCase dicts (same convention as citability_dict/duplicates_dict),
so no response schema classes are needed here.
"""
from fastapi import APIRouter

from app.deps import CurrentOrg, SessionDep, get_owned_brand
from app.envelope import envelope
from app.schemas import PromptCreateIn, PromptUpdateIn
from app.services import visibility as svc

router = APIRouter(prefix="/api/v1", tags=["visibility"])


# ── Competitors tab ──────────────────────────────────────────────────────────

@router.get("/visibility/competitors")
def competitors(brandId: str, session: SessionDep, org: CurrentOrg,
                period: int = 30, metric: str = "visibility"):
    """metric: "visibility" | "share_of_voice" -- the matrix's metric switch.
    Anything else falls back to visibility rather than erroring."""
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.competitors_overview(session, brandId, org.id, days=period, metric=metric))


@router.get("/visibility/share-of-voice")
def share_of_voice(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.share_of_voice(session, brandId, org.id, days=period))


@router.get("/visibility/trends")
def trend_points(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 90,
                 groupBy: str = "competitors", metric: str = "visibility"):
    """groupBy: "competitors" | "platforms" · metric: "visibility" | "share_of_voice"."""
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.trends(session, brandId, org.id, days=period, group_by=groupBy, metric=metric))


# ── Brand Authority tab ──────────────────────────────────────────────────────

@router.get("/visibility/brand-authority")
def brand_authority(brandId: str, session: SessionDep, org: CurrentOrg):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.brand_authority_detail(session, brandId, org.id))


# ── Citation tab ─────────────────────────────────────────────────────────────

@router.get("/visibility/sentiment")
def sentiment(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.sentiment_summary(session, brandId, org.id, days=period))


# The Citation tab's filter bar governs all seven sections at once, so every
# endpoint below takes the same four multi-select params as comma-separated
# lists. Omitting one means "no filter", not "match nothing".
def _filters(citationType: str | None, contentType: str | None,
             topics: str | None, platforms: str | None):
    return svc.parse_citation_filters(
        citation_type=citationType, content_type=contentType,
        topics=topics, platforms=platforms,
    )


@router.get("/visibility/citation-share")
def citation_share(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30,
                   citationType: str | None = None, contentType: str | None = None,
                   topics: str | None = None, platforms: str | None = None):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.citation_share(
        session, brandId, org.id, days=period,
        f=_filters(citationType, contentType, topics, platforms),
    ))


@router.get("/visibility/citation-rank")
def citation_rank(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30,
                  citationType: str | None = None, contentType: str | None = None,
                  topics: str | None = None, platforms: str | None = None):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.citation_rank(
        session, brandId, org.id, days=period,
        f=_filters(citationType, contentType, topics, platforms),
    ))


@router.get("/visibility/citation")
def citation_list(brandId: str, session: SessionDep, org: CurrentOrg,
                  period: int = 30, category: str | None = None,
                  citationType: str | None = None, contentType: str | None = None,
                  topics: str | None = None, platforms: str | None = None):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.citations(
        session, brandId, org.id, days=period, category=category,
        f=_filters(citationType, contentType, topics, platforms),
    ))


@router.get("/visibility/citation-categories")
def citation_category_breakdown(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30,
                                contentType: str | None = None,
                                topics: str | None = None, platforms: str | None = None):
    """No citationType param on purpose -- this section is that filter's own
    control surface, so it must keep reporting every category's count."""
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.citation_categories(
        session, brandId, org.id, days=period,
        f=_filters(None, contentType, topics, platforms),
    ))


@router.get("/visibility/top-citation-domains")
def top_citation_domains(brandId: str, session: SessionDep, org: CurrentOrg,
                         period: int = 30, search: str | None = None,
                         sortBy: str = "recent", page: int = 1, perPage: int = 25,
                         citationType: str | None = None, contentType: str | None = None,
                         topics: str | None = None, platforms: str | None = None):
    """sortBy: "recent" | "context" | "primary"."""
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.top_citation_domains(
        session, brandId, org.id, days=period, search=search, sort_by=sortBy,
        page=page, per_page=perPage,
        f=_filters(citationType, contentType, topics, platforms),
    ))


# ── Prompt tab ───────────────────────────────────────────────────────────────

@router.get("/visibility/top-prompt-movers")
def top_prompt_movers(brandId: str, session: SessionDep, org: CurrentOrg,
                      period: int = 30, threshold: float = svc.DEFAULT_MOVER_THRESHOLD,
                      citationType: str | None = None, contentType: str | None = None,
                      topics: str | None = None, platforms: str | None = None):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.top_prompt_movers(
        session, brandId, org.id, days=period, threshold=threshold,
        f=_filters(citationType, contentType, topics, platforms),
    ))


@router.get("/visibility/missed-coverage")
def missed_coverage(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30,
                    citationType: str | None = None, contentType: str | None = None,
                    topics: str | None = None, platforms: str | None = None):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.missed_coverage(
        session, brandId, org.id, days=period,
        f=_filters(citationType, contentType, topics, platforms),
    ))


@router.get("/prompts")
def list_prompts(brandId: str, session: SessionDep, org: CurrentOrg,
                 topicId: str | None = None, includeArchived: bool = False):
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.list_prompts(
        session, brandId, org.id, topic_id=topicId, include_archived=includeArchived,
    ))


@router.get("/prompts/overview")
def prompts_overview(brandId: str, session: SessionDep, org: CurrentOrg, period: int = 30,
                     topicId: str | None = None, includeArchived: bool = False):
    """Prompts grouped by topic with per-prompt and per-topic metrics -- backs
    the Prompt tab's accordion."""
    get_owned_brand(session, org.id, brandId)
    return envelope(svc.prompts_overview(
        session, brandId, org.id, days=period, topic_id=topicId, include_archived=includeArchived,
    ))


@router.get("/prompts/{prompt_id}/detail")
def prompt_detail(prompt_id: str, session: SessionDep, org: CurrentOrg):
    return envelope(svc.prompt_detail(session, prompt_id, org.id))


@router.post("/prompts")
def create_prompt(body: PromptCreateIn, session: SessionDep, org: CurrentOrg):
    return envelope(svc.create_prompt(session, topic_id=body.topic_id, text=body.text, org_id=org.id))


def _update_prompt(prompt_id: str, body: PromptUpdateIn, session: SessionDep, org: CurrentOrg):
    return envelope(svc.update_prompt(
        session, prompt_id, org.id, text=body.text, status=body.status, topic_id=body.topic_id,
    ))


@router.put("/prompts/{prompt_id}")
def update_prompt(prompt_id: str, body: PromptUpdateIn, session: SessionDep, org: CurrentOrg):
    return _update_prompt(prompt_id, body, session, org)


@router.patch("/prompts/{prompt_id}")
def patch_prompt(prompt_id: str, body: PromptUpdateIn, session: SessionDep, org: CurrentOrg):
    """Same handler as PUT -- PUT here was already semantically a partial
    update (every field is optional), so PATCH is just the correctly-named
    alias new frontend code should use going forward."""
    return _update_prompt(prompt_id, body, session, org)


@router.delete("/prompts/{prompt_id}")
def delete_prompt(prompt_id: str, session: SessionDep, org: CurrentOrg):
    """Archives, never hard-deletes -- see services/visibility.py's archive_prompt."""
    return envelope(svc.archive_prompt(session, prompt_id, org.id))
