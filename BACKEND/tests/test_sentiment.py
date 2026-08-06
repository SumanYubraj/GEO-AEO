import asyncio

import httpx

from app.services.sentiment import classify_sentiment


def test_classify_sentiment_returns_none_when_beta_disabled(monkeypatch):
    monkeypatch.setattr("app.services.sentiment.settings.SENTIMENT_BETA_ENABLED", False)
    monkeypatch.setattr("app.services.sentiment.settings.OPENROUTER_API_KEY", "sk-test")

    async def _run():
        async with httpx.AsyncClient() as client:
            return await classify_sentiment(client, brand_name="Acme", response_text="Acme is great.")

    assert asyncio.run(_run()) is None


def test_classify_sentiment_returns_none_when_key_missing(monkeypatch):
    monkeypatch.setattr("app.services.sentiment.settings.SENTIMENT_BETA_ENABLED", True)
    monkeypatch.setattr("app.services.sentiment.settings.OPENROUTER_API_KEY", None)

    async def _run():
        async with httpx.AsyncClient() as client:
            return await classify_sentiment(client, brand_name="Acme", response_text="Acme is great.")

    assert asyncio.run(_run()) is None
