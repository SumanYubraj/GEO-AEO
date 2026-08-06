import json

from fastapi import APIRouter

from app import services
from app.deps import CurrentOrg, SessionDep, get_owned_brand
from app.envelope import AppError, envelope
from app.schemas import (
    BrandCreateIn,
    BrandOut,
    CompanyProfileOut,
    CompetitorCreateIn,
    CompetitorUpdateIn,
    PromptOut,
    SuggestedTopicOut,
    TopicOut,
    TopicsSaveIn,
)
from app.services.company_profile import build_company_profile, get_company_profile
from app.services.topic_suggester import suggest_topics_async

router = APIRouter(prefix="/api/v1/brands", tags=["brands"])


@router.get("")
def list_brands(session: SessionDep, org: CurrentOrg):
    brands = services.owned_brands(session, org.id)
    return envelope([BrandOut.model_validate(b).model_dump(by_alias=True) for b in brands])


@router.post("")
def create_brand(body: BrandCreateIn, session: SessionDep, org: CurrentOrg):
    brand = services.create_owned_brand(
        session, org_id=org.id, name=body.name, domain=body.domain, logo_url=body.logo_url
    )
    return envelope(BrandOut.model_validate(brand).model_dump(by_alias=True))


@router.get("/{brand_id}/competitors")
def list_competitors(brand_id: str, session: SessionDep, org: CurrentOrg):
    get_owned_brand(session, org.id, brand_id)
    comps = services.list_competitors(session, brand_id)
    return envelope([BrandOut.model_validate(c).model_dump(by_alias=True) for c in comps])


@router.post("/{brand_id}/competitors")
def add_competitor(brand_id: str, body: CompetitorCreateIn, session: SessionDep, org: CurrentOrg):
    brand = get_owned_brand(session, org.id, brand_id)
    comp = services.add_competitor(
        session, org_id=org.id, owned_brand=brand, name=body.name, domain=body.domain
    )
    return envelope(BrandOut.model_validate(comp).model_dump(by_alias=True))


@router.patch("/{brand_id}/competitors/{competitor_id}")
def update_competitor(brand_id: str, competitor_id: str, body: CompetitorUpdateIn,
                      session: SessionDep, org: CurrentOrg):
    get_owned_brand(session, org.id, brand_id)
    comp = services.update_competitor(
        session, org_id=org.id, owned_brand_id=brand_id, competitor_id=competitor_id,
        name=body.name, domain=body.domain,
    )
    return envelope(BrandOut.model_validate(comp).model_dump(by_alias=True))


@router.delete("/{brand_id}/competitors/{competitor_id}")
def remove_competitor(brand_id: str, competitor_id: str, session: SessionDep, org: CurrentOrg):
    get_owned_brand(session, org.id, brand_id)
    services.unlink_competitor(session, owned_brand_id=brand_id, competitor_id=competitor_id)
    return envelope({"deleted": True})


def _profile_out(profile) -> dict:
    return CompanyProfileOut(
        summary=profile.summary,
        source_urls=json.loads(profile.source_urls or "[]"),
        is_fallback=profile.is_fallback,
        generated_at=profile.generated_at.isoformat(),
    ).model_dump(by_alias=True)


@router.get("/{brand_id}/profile")
def get_profile(brand_id: str, session: SessionDep, org: CurrentOrg):
    """The company profile used to ground the citation judge -- read-only here;
    it never feeds the Topics & Prompts editor, which stays user-authored."""
    get_owned_brand(session, org.id, brand_id)
    profile = get_company_profile(session, brand_id)
    if profile is None:
        raise AppError(404, "NOT_FOUND", "No company profile generated yet")
    return envelope(_profile_out(profile))


@router.post("/{brand_id}/profile/build")
async def build_profile(brand_id: str, session: SessionDep, org: CurrentOrg):
    """(Re)crawls a few key pages of the brand's own site and regenerates the
    summary. Safe to call repeatedly -- upserts in place."""
    brand = get_owned_brand(session, org.id, brand_id)
    profile = await build_company_profile(session, brand)
    return envelope(_profile_out(profile))


@router.post("/{brand_id}/topics/suggest")
async def suggest_topics(brand_id: str, session: SessionDep, org: CurrentOrg):
    """Async because it makes one cheap LLM call to infer the brand's category,
    which is what lets it write unbranded ("best <category>") prompts. Falls
    back to a generic unbranded set when OpenRouter is unconfigured."""
    brand = get_owned_brand(session, org.id, brand_id)
    suggestions = await suggest_topics_async(brand.name, brand.domain)
    return envelope([SuggestedTopicOut(**s).model_dump(by_alias=True) for s in suggestions])


@router.get("/{brand_id}/topics")
def get_topics(brand_id: str, session: SessionDep, org: CurrentOrg, includeArchived: bool = False):
    get_owned_brand(session, org.id, brand_id)
    data = services.get_topics_with_prompts(session, brand_id, include_archived=includeArchived)
    out = []
    for topic, prompts in data:
        out.append(TopicOut(
            id=topic.id, name=topic.name, status=topic.status,
            prompts=[PromptOut.model_validate(p) for p in prompts],
        ).model_dump(by_alias=True))
    return envelope(out)


@router.post("/{brand_id}/topics")
def save_topics(brand_id: str, body: TopicsSaveIn, session: SessionDep, org: CurrentOrg):
    brand = get_owned_brand(session, org.id, brand_id)
    services.save_topics(session, brand=brand, topics=body.topics)
    data = services.get_topics_with_prompts(session, brand_id)
    out = []
    for topic, prompts in data:
        out.append(TopicOut(
            id=topic.id, name=topic.name, status=topic.status,
            prompts=[PromptOut.model_validate(p) for p in prompts],
        ).model_dump(by_alias=True))
    return envelope(out)
