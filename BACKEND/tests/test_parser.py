from app.services.engines.base import RawResponse
from app.services.parser import detect_mentions, extract_cited_urls, parse_response


def test_detect_mentions_found():
    status, mentioned, mentioned_competitors = detect_mentions(
        "Acme is a great choice for CRM software.",
        brand_names=["Acme"], competitor_names=["Globex"],
    )
    assert status == "mentioned"
    assert mentioned == ["Acme"]
    assert mentioned_competitors == []


def test_detect_mentions_competitors_only():
    status, mentioned, mentioned_competitors = detect_mentions(
        "Globex and Initech are popular options.",
        brand_names=["Acme"], competitor_names=["Globex", "Initech"],
    )
    assert status == "competitors_only"
    assert mentioned == []
    assert mentioned_competitors == ["Globex", "Initech"]


def test_detect_mentions_not_mentioned():
    status, mentioned, mentioned_competitors = detect_mentions(
        "There are many CRM tools on the market.",
        brand_names=["Acme"], competitor_names=["Globex"],
    )
    assert status == "not_mentioned"
    assert mentioned == []
    assert mentioned_competitors == []


def test_detect_mentions_records_competitors_alongside_owned_brand():
    # Both owned brand and a competitor appear -- status follows the owned
    # brand, but the competitor mention is still recorded for share-of-voice.
    status, mentioned, mentioned_competitors = detect_mentions(
        "Acme and Globex are both solid CRM options.",
        brand_names=["Acme"], competitor_names=["Globex"],
    )
    assert status == "mentioned"
    assert mentioned == ["Acme"]
    assert mentioned_competitors == ["Globex"]


def test_detect_mentions_word_boundary_no_partial_match():
    # "Ace" must not match inside "Acme" or vice versa
    status, _, _ = detect_mentions("AcmeCorp builds tools.", brand_names=["Acme"], competitor_names=[])
    assert status == "not_mentioned"


def test_extract_cited_urls_classifies_owned_competitor_earned():
    text = (
        "Learn more at https://acme.com/pricing, compare with https://globex.com, "
        "and read this review on https://techcrunch.com/2024/acme-review."
    )
    urls = extract_cited_urls(text, owned_domain="acme.com", competitor_domains=["globex.com"])
    by_domain = {u.domain: u for u in urls}
    assert by_domain["acme.com"].citation_category == "owned"
    assert by_domain["globex.com"].citation_category == "competitor"
    assert by_domain["techcrunch.com"].citation_category == "earned"


def test_extract_cited_urls_dedupes_domain_and_strips_trailing_punct():
    text = "See https://acme.com/a and also https://acme.com/b."
    urls = extract_cited_urls(text, owned_domain="acme.com", competitor_domains=[])
    assert len(urls) == 1
    assert urls[0].url == "https://acme.com/a"  # first occurrence wins


def test_extract_cited_urls_classifies_social_and_video():
    text = "Watch https://youtube.com/watch?v=123 or follow https://x.com/acme"
    urls = extract_cited_urls(text, owned_domain="acme.com", competitor_domains=[])
    by_domain = {u.domain: u for u in urls}
    assert by_domain["youtube.com"].type == "video"
    assert by_domain["x.com"].type == "social_post"
    assert by_domain["x.com"].citation_category == "social"


def test_parse_response_error_short_circuits():
    resp = RawResponse(text="", latency_ms=0, error="timeout")
    parsed = parse_response(
        resp, brand_name="Acme", owned_domain="acme.com",
        competitor_names=["Globex"], competitor_domains=["globex.com"],
    )
    assert parsed.status == "error"
    assert parsed.cited_urls == []


def test_parse_response_marks_primary_mention_near_brand_name():
    filler = "This sentence exists only to push the next citation well past the proximity window. " * 2
    text = f"Acme (https://acme.com) is well reviewed. {filler}See also https://random-blog.com for something else entirely."
    resp = RawResponse(text=text, latency_ms=120)
    parsed = parse_response(
        resp, brand_name="Acme", owned_domain="acme.com",
        competitor_names=[], competitor_domains=[],
    )
    assert parsed.status == "mentioned"
    by_domain = {u.domain: u for u in parsed.cited_urls}
    assert by_domain["acme.com"].is_primary_mention is True
    assert by_domain["random-blog.com"].is_primary_mention is False
