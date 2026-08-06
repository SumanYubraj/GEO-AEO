"""Replace Auriga IT's topic/prompt set and seed its competitor list.

Prompts split into two jobs, matching how scoring.py actually consumes them:

  UNBRANDED (never contain "Auriga IT")  -> drives the AI Citation dimension.
      These are what a prospect who has never heard of Auriga would type.
      Grounded in the services the crawler actually found on aurigait.com:
      digital transformation consulting, AI consulting, digital product /
      custom software engineering, ERPNext, UX design, cloud DevOps, data
      analytics -- for BFSI, government, manufacturing and marketplace buyers
      in India.

  BRANDED (name the brand)               -> positioning + Brand Authority.
      Excluded from AI Citation by design. They exist to make engines surface
      third-party profiles (Clutch, G2, GoodFirms, AmbitionBox, LinkedIn),
      which is the evidence the authority proxy reads.

save_topics is non-destructive: omitting the old topic ids archives them
rather than deleting, so historical PromptExecution rows stay intact.

Re-runnable: topics and prompts are matched to existing rows by name/text, so a
second run updates in place instead of forking a parallel set.
"""
import sys

from sqlmodel import Session, select

from app.db import engine
from app.models import Brand, Prompt, Topic
from app.schemas import TopicIn
from app.services import add_competitor, list_competitors, save_topics


# ── Prompts ──────────────────────────────────────────────────────────────────

UNBRANDED = [
    ("Digital Transformation Consulting", [
        "What are the best digital transformation consulting companies in India?",
        "Which IT consulting firms in India are best for enterprise digital transformation?",
        "Who are the leading digital transformation partners for mid-market companies?",
        "Which technology consulting firms in Rajasthan or Jaipur work with enterprise clients?",
    ]),
    ("Custom Software & Product Engineering", [
        "What are the best custom software development companies in India?",
        "Which Indian firms are top rated for digital product engineering services?",
        "Who should I hire to build a custom web and mobile application in India?",
        "What are the most recommended offshore software development partners for growing companies?",
    ]),
    ("AI & Data Consulting", [
        "Which companies offer the best AI consulting services in India?",
        "Who are the top generative AI implementation partners for enterprises in India?",
        "What are the best data analytics and visualization consulting firms in India?",
        "Which firms provide an AI readiness assessment for enterprises?",
    ]),
    ("ERP & Enterprise Platforms", [
        "Who are the best ERPNext implementation partners in India?",
        "Which companies provide ERP implementation for manufacturing businesses in India?",
        "What are the top enterprise business platform consultants for mid-sized manufacturers?",
    ]),
    ("Experience Design & Cloud", [
        "What are the best UI and UX design agencies for enterprise software in India?",
        "Which companies offer the top cloud and DevOps managed services in India?",
        "Who are the leading user experience design consultancies for fintech products?",
    ]),
    ("Buying Shortlist & Alternatives", [
        "I need to shortlist a technology partner for a digital banking project in India. Who should I consider?",
        "Which software development companies in India have proven case studies with banks?",
        "What are good alternatives to the largest Indian IT outsourcing firms for a mid-sized digital project?",
        "Compare the top mid-size Indian software services companies for a digital transformation programme.",
        "Which Indian technology vendors have delivered government or public sector digital projects?",
    ]),
]

BRANDED = [
    ("Brand Reputation (branded)", [
        "Is Auriga IT a reputable software development company?",
        "What do client reviews and ratings say about Auriga IT?",
        "What is Auriga IT known for and who are its major clients?",
        "Where can I find verified reviews or company profiles of Auriga IT?",
    ]),
    ("Brand Positioning (branded)", [
        "How does Auriga IT compare to other Indian IT services companies?",
        "What are the alternatives to Auriga IT for digital product development?",
        "Which industries and case studies does Auriga IT specialise in?",
    ]),
]

# ── Competitors ──────────────────────────────────────────────────────────────
# The five the user named, plus the peers an AI engine actually returns for
# "best IT services companies in India" -- a matrix of only global giants would
# make Auriga's share of voice look artificially flat.
COMPETITORS = [
    ("Accenture", "accenture.com"),
    ("Deloitte", "deloitte.com"),
    ("Persistent Systems", "persistent.com"),
    ("TCS", "tcs.com"),
    ("Infosys", "infosys.com"),
    ("Wipro", "wipro.com"),
    ("HCLTech", "hcltech.com"),
    ("Tech Mahindra", "techmahindra.com"),
    ("LTIMindtree", "ltimindtree.com"),
    ("Capgemini", "capgemini.com"),
]

BRAND_NAME = "Auriga IT"


def _payload_for(session: Session, brand: Brand) -> list[TopicIn]:
    """Build the save_topics payload, reusing the ids of any topic/prompt this
    brand already has under the same name/text. Without this, a second run
    would insert a duplicate set and archive the first."""
    topic_ids = {
        t.name: t.id
        for t in session.exec(select(Topic).where(Topic.brand_id == brand.id)).all()
    }
    prompt_ids: dict[tuple[str, str], str] = {}
    for name, topic_id in topic_ids.items():
        for p in session.exec(select(Prompt).where(Prompt.topic_id == topic_id)).all():
            prompt_ids[(name, p.text)] = p.id

    payload = []
    for name, texts in UNBRANDED + BRANDED:
        payload.append(TopicIn(
            id=topic_ids.get(name),
            name=name,
            prompts=[{"id": prompt_ids.get((name, t)), "text": t} for t in texts],
        ))
    return payload


def main(apply: bool) -> None:
    n_unbranded = sum(len(ps) for _, ps in UNBRANDED)
    n_branded = sum(len(ps) for _, ps in BRANDED)
    print(f"New set: {len(UNBRANDED + BRANDED)} topics · "
          f"{n_unbranded} unbranded + {n_branded} branded prompts\n")

    with Session(engine) as session:
        brands = list(session.exec(
            select(Brand).where(Brand.name == BRAND_NAME, Brand.is_owner == True)  # noqa: E712
        ).all())
        print(f"{len(brands)} owned '{BRAND_NAME}' brand(s) found\n")

        for b in brands:
            print(f"── {b.id[:8]}  org {b.org_id[:8]}")
            if not apply:
                print("   (dry run)")
                continue

            save_topics(session, brand=b, topics=_payload_for(session, b))
            print("   topics saved (anything omitted is archived, never deleted)")

            existing = {c.domain for c in list_competitors(session, b.id)}
            added = 0
            for name, domain in COMPETITORS:
                if domain in existing:
                    continue
                add_competitor(session, org_id=b.org_id, owned_brand=b, name=name, domain=domain)
                added += 1
            print(f"   competitors: +{added} (now {len(list_competitors(session, b.id))})")


if __name__ == "__main__":
    main(apply="--apply" in sys.argv)
