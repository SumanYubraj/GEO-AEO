"""Regression tests for services.save_topics -- CP0's non-destructive rewrite.

Before this fix, save_topics hard-deleted every Topic/Prompt for a brand and
recreated them with fresh ids on every save, silently orphaning any
PromptExecution rows (FK to prompt.id, unenforced by SQLite). Opening the
Topics screen and pressing Continue with zero edits was enough to wipe every
prompt id. test_executions_survive_a_topic_save is the regression test for
that whole incident.
"""
import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from sqlmodel import Session, SQLModel, create_engine, select

from app import services
from app.envelope import AppError
from app.models import AnalysisRun, Prompt, PromptExecution, RunStatus, Topic
from app.schemas import TopicIn
from app.services import ARCHIVED


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        yield s


@pytest.fixture
def brand(session):
    user, _ = services.register(session, email="a@b.com", password="hunter2pass", org_name="Acme Org")
    return services.create_owned_brand(session, org_id=user.org_id, name="Acme", domain="acme.com", logo_url=None)


def _topics(*specs):
    """specs: list of (id_or_None, name, [(id_or_None, text), ...])."""
    return [
        TopicIn(id=tid, name=name, prompts=[{"id": pid, "text": text} for pid, text in prompts])
        for tid, name, prompts in specs
    ]


def _save(session, brand, *specs):
    return services.save_topics(session, brand=brand, topics=_topics(*specs))


def _all_topics_incl_archived(session, brand_id):
    return services.get_topics_with_prompts(session, brand_id, include_archived=True)


def test_resubmitting_same_payload_preserves_prompt_ids(session, brand):
    _save(session, brand, (None, "Brand Awareness", [(None, "What is Acme and what do they do?")]))
    topics = _all_topics_incl_archived(session, brand.id)
    topic, prompts = topics[0]
    prompt_id = prompts[0].id

    _save(session, brand, (topic.id, "Brand Awareness", [(prompt_id, "What is Acme and what do they do?")]))

    topics_after = _all_topics_incl_archived(session, brand.id)
    assert len(topics_after) == 1
    assert topics_after[0][0].id == topic.id
    assert topics_after[0][1][0].id == prompt_id
    assert topics_after[0][1][0].status == "active"


def test_resubmitting_without_ids_creates_new_rows_and_archives_old(session, brand):
    _save(session, brand, (None, "Brand Awareness", [(None, "What is Acme and what do they do?")]))
    old_topic, old_prompts = _all_topics_incl_archived(session, brand.id)[0]
    old_prompt_id = old_prompts[0].id

    # Legacy client shape: no ids at all (e.g. the pre-fix setup wizard).
    _save(session, brand, (None, "Brand Awareness", [(None, "What is Acme and what do they do?")]))

    topics = _all_topics_incl_archived(session, brand.id)
    assert len(topics) == 2  # old topic archived, new one created -- not merged by name
    statuses = {t.id: t.status for t, _ in topics}
    assert statuses[old_topic.id] == ARCHIVED
    old_prompt_row = session.get(Prompt, old_prompt_id)
    assert old_prompt_row is not None
    assert old_prompt_row.status == ARCHIVED


def test_omitted_prompt_is_archived_not_deleted(session, brand):
    _save(session, brand, (None, "Topic", [(None, "First prompt about Acme."), (None, "Second prompt about Acme.")]))
    topic, prompts = _all_topics_incl_archived(session, brand.id)[0]
    keep_id, drop_id = prompts[0].id, prompts[1].id

    _save(session, brand, (topic.id, "Topic", [(keep_id, "First prompt about Acme.")]))

    dropped = session.get(Prompt, drop_id)
    assert dropped is not None
    assert dropped.status == ARCHIVED
    kept = session.get(Prompt, keep_id)
    assert kept.status == "active"


def test_omitted_topic_archives_topic_and_its_prompts(session, brand):
    _save(session, brand,
          (None, "Keep", [(None, "A prompt about Acme here.")]),
          (None, "Drop", [(None, "Another prompt about Acme.")]))
    topics = _all_topics_incl_archived(session, brand.id)
    keep_topic = next(t for t, _ in topics if t.name == "Keep")
    drop_topic, drop_prompts = next((t, p) for t, p in topics if t.name == "Drop")
    keep_prompt_id = next(p.id for t, ps in topics if t.name == "Keep" for p in ps)

    _save(session, brand, (keep_topic.id, "Keep", [(keep_prompt_id, "A prompt about Acme here.")]))

    assert session.get(Topic, drop_topic.id).status == ARCHIVED
    for p in drop_prompts:
        assert session.get(Prompt, p.id).status == ARCHIVED


def test_executions_survive_a_topic_save(session, brand):
    """The regression test for this whole ticket."""
    _save(session, brand, (None, "Topic", [(None, "A prompt about Acme software.")]))
    topic, prompts = _all_topics_incl_archived(session, brand.id)[0]
    prompt_id = prompts[0].id

    run = AnalysisRun(brand_id=brand.id, status=RunStatus.completed, total_prompts=1, completed_prompts=1)
    session.add(run)
    session.commit()
    session.refresh(run)
    session.add(PromptExecution(
        run_id=run.id, prompt_id=prompt_id, platform="openai", status="mentioned",
        mentioned_brands=json.dumps(["Acme"]), cited_urls="[]",
    ))
    session.commit()

    # Open the topics screen and press Continue with zero edits -- the exact
    # gesture that used to wipe every id.
    _save(session, brand, (topic.id, "Topic", [(prompt_id, "A prompt about Acme software.")]))

    orphans = session.exec(
        select(PromptExecution).where(PromptExecution.prompt_id == prompt_id)
    ).all()
    assert len(orphans) == 1
    assert session.get(Prompt, prompt_id) is not None
    assert session.get(Prompt, prompt_id).status == "active"

    # Now actually delete it (archive) and confirm the execution row still resolves.
    _save(session, brand, (topic.id, "Topic", []))
    assert session.get(Prompt, prompt_id).status == ARCHIVED
    still_there = session.exec(
        select(PromptExecution).where(PromptExecution.prompt_id == prompt_id)
    ).all()
    assert len(still_there) == 1


def test_resubmitting_archived_id_reactivates(session, brand):
    _save(session, brand, (None, "Topic", [(None, "A prompt about Acme software.")]))
    topic, prompts = _all_topics_incl_archived(session, brand.id)[0]
    prompt_id = prompts[0].id

    _save(session, brand, (topic.id, "Topic", []))  # archive it
    assert session.get(Prompt, prompt_id).status == ARCHIVED

    _save(session, brand, (topic.id, "Topic", [(prompt_id, "A prompt about Acme software.")]))
    assert session.get(Prompt, prompt_id).status == "active"


def test_prompt_under_10_chars_rejected_by_schema_before_reaching_save_topics():
    """PromptIn.text (schemas.py) enforces min_length=10 on the raw string --
    this is what actually protects the real /brands/{id}/topics endpoint,
    since FastAPI validates the request body before the handler ever runs."""
    with pytest.raises(ValidationError):
        TopicIn(name="Topic", prompts=["short"])


def test_prompt_whitespace_padded_under_10_raises_422_with_field(session, brand):
    """The one gap schema-level min_length can't catch: raw length >= 10 but
    the content is empty once whitespace is trimmed. save_topics catches this
    itself since stripping can only shrink text, never grow it past 500."""
    with pytest.raises(AppError) as exc:
        _save(session, brand, (None, "Topic", [(None, " " * 10)]))
    assert exc.value.status_code == 422
    assert exc.value.field == "topics.0.prompts.0.text"


def test_unknown_topic_id_raises_404(session, brand):
    with pytest.raises(AppError) as exc:
        _save(session, brand, ("does-not-exist", "Topic", [(None, "A prompt about Acme software.")]))
    assert exc.value.status_code == 404
    assert exc.value.field == "topics.0.id"


def test_topic_id_from_another_brand_raises_404(session, brand):
    other_user, _ = services.register(session, email="c@d.com", password="hunter2pass", org_name="Other Org")
    other_brand = services.create_owned_brand(
        session, org_id=other_user.org_id, name="Globex", domain="globex.com", logo_url=None,
    )
    _save(session, other_brand, (None, "Topic", [(None, "A prompt about Globex software.")]))
    other_topic_id = _all_topics_incl_archived(session, other_brand.id)[0][0].id

    with pytest.raises(AppError) as exc:
        _save(session, brand, (other_topic_id, "Topic", [(None, "A prompt about Acme software.")]))
    assert exc.value.status_code == 404


def test_created_at_preserved_on_text_edit(session, brand):
    _save(session, brand, (None, "Topic", [(None, "A prompt about Acme software.")]))
    topic, prompts = _all_topics_incl_archived(session, brand.id)[0]
    prompt_id, original_created_at = prompts[0].id, prompts[0].created_at

    _save(session, brand, (topic.id, "Topic", [(prompt_id, "An edited prompt about Acme software.")]))

    edited = session.get(Prompt, prompt_id)
    assert edited.text == "An edited prompt about Acme software."
    assert edited.created_at == original_created_at
