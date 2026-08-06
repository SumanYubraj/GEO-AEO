"""CP1: tenancy hardening for update_prompt's topic-move and status writes,
plus the unlink/re-link competitor behaviour."""
import pytest
from sqlmodel import Session, SQLModel, create_engine, select

from app import services
from app.envelope import AppError
from app.models import Brand, BrandCompetitor, Prompt, Topic
from app.schemas import TopicIn
from app.services import visibility as svc


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


def _brand_with_prompt(session, *, org_name="Acme Org", brand_name="Acme", domain="acme.com"):
    user, _ = services.register(session, email=f"{brand_name.lower()}@b.com", password="hunter2pass", org_name=org_name)
    brand = services.create_owned_brand(session, org_id=user.org_id, name=brand_name, domain=domain, logo_url=None)
    services.save_topics(session, brand=brand, topics=[
        TopicIn(name="Topic", prompts=["A prompt about the brand here."]),
    ])
    topic, prompts = services.get_topics_with_prompts(session, brand.id)[0]
    return user, brand, topic, prompts[0]


def test_update_prompt_cannot_move_prompt_to_another_orgs_topic(session):
    _, brand_a, topic_a, prompt_a = _brand_with_prompt(session, org_name="Org A", brand_name="Acme", domain="acme.com")
    _, brand_b, topic_b, _ = _brand_with_prompt(session, org_name="Org B", brand_name="Globex", domain="globex.com")

    with pytest.raises(AppError) as exc:
        svc.update_prompt(session, prompt_a.id, brand_a.org_id, topic_id=topic_b.id)
    assert exc.value.status_code == 404

    unchanged = session.get(Prompt, prompt_a.id)
    assert unchanged.topic_id == topic_a.id


def test_update_prompt_cannot_move_prompt_to_another_brand_in_same_org(session):
    user, _ = services.register(session, email="multi@b.com", password="hunter2pass", org_name="MultiBrand Org")
    brand1 = services.create_owned_brand(session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None)
    brand2 = services.create_owned_brand(session, org_id=user.org_id, name="Widgets", domain="widgets.com", logo_url=None)

    services.save_topics(session, brand=brand1, topics=[TopicIn(name="T1", prompts=["A prompt about Acme here."])])
    services.save_topics(session, brand=brand2, topics=[TopicIn(name="T2", prompts=["A prompt about Widgets here."])])
    topic1, prompts1 = services.get_topics_with_prompts(session, brand1.id)[0]
    topic2, _ = services.get_topics_with_prompts(session, brand2.id)[0]
    prompt1 = prompts1[0]

    with pytest.raises(AppError) as exc:
        svc.update_prompt(session, prompt1.id, user.org_id, topic_id=topic2.id)
    assert exc.value.status_code == 404

    unchanged = session.get(Prompt, prompt1.id)
    assert unchanged.topic_id == topic1.id


def test_update_prompt_can_move_within_same_brand(session):
    _, brand, topic_a, prompt = _brand_with_prompt(session)
    services.save_topics(session, brand=brand, topics=[
        TopicIn(id=topic_a.id, name="Topic", prompts=[{"id": prompt.id, "text": prompt.text}]),
        TopicIn(name="Second Topic", prompts=[]),
    ])
    topics = services.get_topics_with_prompts(session, brand.id)
    topic_b = next(t for t, _ in topics if t.name == "Second Topic")

    result = svc.update_prompt(session, prompt.id, brand.org_id, topic_id=topic_b.id)
    assert result["topicId"] == topic_b.id


def test_update_prompt_rejects_unknown_status(session):
    _, brand, _, prompt = _brand_with_prompt(session)
    with pytest.raises(AppError) as exc:
        svc.update_prompt(session, prompt.id, brand.org_id, status="deleted")
    assert exc.value.status_code == 422
    assert exc.value.field == "status"


def test_update_prompt_accepts_valid_statuses(session):
    _, brand, _, prompt = _brand_with_prompt(session)
    for status in ("active", "paused", "archived"):
        result = svc.update_prompt(session, prompt.id, brand.org_id, status=status)
        assert result["status"] == status


def test_archive_prompt_excluded_from_active_prompts(session):
    """Proves zero LLM cost for archived prompts -- the whole point of the
    active|paused|archived vocabulary."""
    from app.services.engines.orchestrator import active_prompts

    _, brand, _, prompt = _brand_with_prompt(session)
    assert len(active_prompts(session, brand.id)) == 1

    svc.archive_prompt(session, prompt.id, brand.org_id)
    assert len(active_prompts(session, brand.id)) == 0


def test_unlink_competitor_keeps_brand_row_and_share_of_voice(session):
    user, _ = services.register(session, email="x@y.com", password="hunter2pass", org_name="Acme Org")
    brand = services.create_owned_brand(session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None)
    competitor = services.add_competitor(session, org_id=user.org_id, owned_brand=brand, name="Globex", domain="globex.com")

    services.unlink_competitor(session, owned_brand_id=brand.id, competitor_id=competitor.id)

    still_there = session.get(Brand, competitor.id)
    assert still_there is not None
    assert still_there.name == "Globex"
    link = session.get(BrandCompetitor, (brand.id, competitor.id))
    assert link is None
    assert services.list_competitors(session, brand.id) == []


def test_readd_competitor_relinks_existing_brand(session):
    user, _ = services.register(session, email="x@y.com", password="hunter2pass", org_name="Acme Org")
    brand = services.create_owned_brand(session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None)
    first = services.add_competitor(session, org_id=user.org_id, owned_brand=brand, name="Globex", domain="globex.com")
    services.unlink_competitor(session, owned_brand_id=brand.id, competitor_id=first.id)

    second = services.add_competitor(session, org_id=user.org_id, owned_brand=brand, name="Globex Inc", domain="globex.com")

    assert second.id == first.id  # re-linked the same row, not a new one
    assert second.name == "Globex Inc"
    all_brands = session.exec(select(Brand).where(Brand.org_id == user.org_id, Brand.is_owner == False)).all()  # noqa: E712
    assert len(all_brands) == 1  # no orphan duplicate created
