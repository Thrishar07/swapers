"""AI service orchestration, provider selection, and semantic similarity bridge."""

import math
from functools import lru_cache

from app.ai.base import AIProvider, ListingDraftResult, ValuationResult
from app.ai.fallback_provider import FallbackProvider, local_semantic_similarity
from app.ai.gemini_provider import GeminiProvider
from app.core.config import get_settings


@lru_cache
def get_ai_provider() -> AIProvider:
    settings = get_settings()
    choice = (settings.ai_provider or "auto").lower()
    if choice in ("auto", "gemini") and settings.gemini_api_key:
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    return FallbackProvider()


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (na * nb)))


def build_semantic_fn():
    """
    Return a callable `(text_a, text_b) -> float | None` used by both the
    Direct Matcher and Multi-Person Cycle Engine.
    Uses remote embeddings when configured (with per-request memoization),
    otherwise uses concept-expanded offline semantic similarity!
    """
    provider = get_ai_provider()
    embed_cache: dict[str, list[float] | None] = {}

    def _semantic(text_a: str, text_b: str) -> float | None:
        if isinstance(provider, FallbackProvider):
            return local_semantic_similarity(text_a, text_b)

        if text_a not in embed_cache:
            embed_cache[text_a] = provider.embed(text_a)
        if text_b not in embed_cache:
            embed_cache[text_b] = provider.embed(text_b)
        va, vb = embed_cache[text_a], embed_cache[text_b]
        if va and vb and len(va) == len(vb):
            return round(_cosine(va, vb), 4)
        return local_semantic_similarity(text_a, text_b)

    return _semantic


def draft_from_text(rough_text: str) -> ListingDraftResult:
    return get_ai_provider().draft_listing(rough_text)


def analyze_item_image(image_url: str | None, filename_hint: str = "") -> ListingDraftResult:
    return get_ai_provider().analyze_image(image_url, filename_hint)


def estimate_indicative_value(
    *, title: str, category: str, condition: str, description: str, currency: str = "INR"
) -> ValuationResult:
    return get_ai_provider().estimate_value(
        title=title,
        category=category,
        condition=condition,
        description=description,
        currency=currency,
    )
