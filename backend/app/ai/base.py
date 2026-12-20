from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class ListingDraftResult:
    title: str
    category: str
    condition_hint: str
    description: str
    tags: list[str]
    suggested_wants: list[str]
    provider: str
    note: str = ""


@dataclass
class ValuationResult:
    min_value: int | None
    max_value: int | None
    currency: str
    confidence: str  # low | medium | high
    disclaimer: str
    reasoning: str
    provider: str


class AIProvider(ABC):
    """Provider-agnostic interface so Gemini, OpenAI, or Fallback swap cleanly via env vars."""

    name: str = "base"

    @abstractmethod
    def analyze_image(self, image_url: str | None, filename_hint: str = "") -> ListingDraftResult:
        raise NotImplementedError

    @abstractmethod
    def draft_listing(self, rough_text: str) -> ListingDraftResult:
        raise NotImplementedError

    @abstractmethod
    def estimate_value(
        self, *, title: str, category: str, condition: str, description: str, currency: str = "INR"
    ) -> ValuationResult:
        raise NotImplementedError

    @abstractmethod
    def explain_match(self, summary_facts: list[str]) -> str:
        raise NotImplementedError

    @abstractmethod
    def embed(self, text: str) -> list[float] | None:
        raise NotImplementedError
