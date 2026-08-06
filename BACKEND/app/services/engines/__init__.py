from app.config import settings
from app.services.engines.base import EngineClient, RawResponse
from app.services.engines.openrouter import OpenRouterClient

# The platforms the product reports on. All three are served by one OpenRouter
# key -- only the model slug differs. Google AI Overviews is intentionally
# absent (no public API); it renders as `not_ready` in Platform Readiness.
PLATFORM_MODELS: dict[str, str] = {
    "openai": settings.OPENROUTER_MODEL_OPENAI,
    "gemini": settings.OPENROUTER_MODEL_GEMINI,
    "perplexity": settings.OPENROUTER_MODEL_PERPLEXITY,
}

ALL_CLIENTS: list[EngineClient] = [
    OpenRouterClient(platform, model) for platform, model in PLATFORM_MODELS.items()
]


def configured_clients() -> list[EngineClient]:
    """Platforms we can actually call. With OpenRouter this is all-or-nothing:
    one key enables every platform, so an empty list means OPENROUTER_API_KEY
    is unset."""
    return [c for c in ALL_CLIENTS if c.is_configured()]


__all__ = [
    "EngineClient", "RawResponse", "OpenRouterClient",
    "PLATFORM_MODELS", "ALL_CLIENTS", "configured_clients",
]
