"""
Deterministic smart fallback AI provider.
Ensures Swapers stays 100% functional without external API keys or during quota/network outages.
"""

import re
from app.ai.base import AIProvider, ListingDraftResult, ValuationResult
from app.matching.similarity import tokenize
from app.models.listing import ALLOWED_CATEGORIES

CATEGORY_KEYWORDS: list[tuple[str, set[str]]] = [
    ("electronics", {"laptop", "phone", "keyboard", "headphone", "earbud", "camera", "lens", "monitor", "tablet", "mouse", "speaker", "usb", "macbook", "ipad", "tv", "drone"}),
    ("musical_instruments", {"guitar", "piano", "synth", "ukulele", "violin", "drum", "amplifier", "mic", "microphone", "casio"}),
    ("sports_fitness", {"bicycle", "bike", "cycle", "dumbbell", "yoga", "racket", "cricket", "football", "treadmill", "helmet", "skates"}),
    ("books_education", {"book", "textbook", "novel", "notes", "course", "guide", "algorithm", "calculus", "kindle"}),
    ("furniture", {"chair", "desk", "table", "lamp", "sofa", "bookshelf", "bed", "wardrobe", "stool"}),
    ("home_appliances", {"blender", "toaster", "kettle", "vacuum", "iron", "microwave", "airfryer", "purifier", "fan"}),
    ("clothing_accessories", {"jacket", "shirt", "shoes", "sneaker", "watch", "bag", "backpack", "sunglasses", "hoodie"}),
    ("toys_games", {"console", "playstation", "xbox", "nintendo", "lego", "boardgame", "chess", "puzzle", "toy"}),
]

# Concept groups for offline semantic similarity boost
CONCEPT_GROUPS: list[frozenset[str]] = [
    frozenset({"laptop", "notebook", "ultrabook", "macbook", "computer", "pc", "chromebook"}),
    frozenset({"headphone", "headphones", "headset", "earphone", "earphones", "earbud", "earbuds", "anc", "audio", "airpod"}),
    frozenset({"bicycle", "bike", "cycle", "commuter", "mtb", "cycling"}),
    frozenset({"camera", "mirrorless", "dslr", "lens", "photography", "cam"}),
    frozenset({"keyboard", "mech", "mechanical", "keycap", "typing", "board"}),
    frozenset({"guitar", "acoustic", "electric", "ukulele", "string"}),
    frozenset({"book", "textbook", "novel", "reading", "study", "manual"}),
    frozenset({"chair", "ergonomic", "seat", "furniture", "desk"}),
    frozenset({"phone", "smartphone", "mobile", "iphone", "android"}),
    frozenset({"mouse", "trackpad", "ergonomic", "wireless"}),
]

BASE_VALUE_INR: dict[str, tuple[int, int]] = {
    "electronics": (4000, 12000),
    "musical_instruments": (3500, 11000),
    "sports_fitness": (2500, 10000),
    "books_education": (300, 1200),
    "furniture": (2000, 8000),
    "home_appliances": (1500, 6000),
    "clothing_accessories": (800, 3500),
    "toys_games": (1000, 4500),
    "other": (800, 3000),
}

SPECIFIC_VALUES_INR: dict[str, tuple[int, int]] = {
    "laptop": (22000, 45000),
    "macbook": (35000, 70000),
    "camera": (18000, 42000),
    "mirrorless": (25000, 52000),
    "bicycle": (8000, 22000),
    "bike": (8000, 22000),
    "keyboard": (3000, 9000),
    "headphone": (3500, 12000),
    "guitar": (4500, 14000),
    "monitor": (6000, 16000),
}

CONDITION_MULT = {"new": 1.15, "like_new": 0.95, "good": 0.78, "fair": 0.58}

SUGGESTED_WANTS_BY_CAT: dict[str, list[str]] = {
    "electronics": ["Wireless Headphones", "Mechanical Keyboard", "External Monitor"],
    "sports_fitness": ["Smartwatch", "Backpack", "Laptop for Coding"],
    "musical_instruments": ["Studio Headphones", "USB Microphone", "Bluetooth Speaker"],
    "books_education": ["Study Lamp", "Scientific Calculator", "Programming Books"],
    "furniture": ["Desk Lamp", "Bookshelf", "Bluetooth Speaker"],
    "home_appliances": ["Air Purifier", "Desk Lamp", "Smart Plugs"],
    "clothing_accessories": ["Everyday Backpack", "Analog Watch", "Sunglasses"],
    "toys_games": ["Mechanical Keyboard", "Board Games", "Headset"],
    "other": ["Books", "Desk Accessories", "Headphones"],
}


def concept_expand(tokens: set[str]) -> set[str]:
    expanded = set(tokens)
    for group in CONCEPT_GROUPS:
        if expanded & group:
            expanded |= group
    return expanded


def local_semantic_similarity(text_a: str, text_b: str) -> float:
    toks_a = set(tokenize(text_a))
    toks_b = set(tokenize(text_b))
    if not toks_a or not toks_b:
        return 0.0
    exp_a = concept_expand(toks_a)
    exp_b = concept_expand(toks_b)
    inter = len(exp_a & exp_b)
    union = len(exp_a | exp_b)
    # Also reward overlap with the smaller query
    min_cov = len(toks_a & exp_b) / max(1, len(toks_a))
    min_cov2 = len(toks_b & exp_a) / max(1, len(toks_b))
    jaccard = inter / union if union else 0.0
    return round(min(1.0, max(jaccard, 0.5 * jaccard + 0.5 * max(min_cov, min_cov2))), 4)


def _infer_category(text: str) -> str:
    low = text.lower()
    words = set(re.findall(r"[a-z0-9]+", low))
    stemmed = set(tokenize(low))
    combined = words | stemmed
    best_cat = "other"
    best_hits = 0
    for cat, kws in CATEGORY_KEYWORDS:
        hits = len(combined & kws)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat if best_cat in ALLOWED_CATEGORIES else "other"


def _infer_condition(text: str) -> str:
    low = text.lower()
    if any(k in low for k in ("unopened", "sealed", "brand new")):
        return "new"
    if any(k in low for k in ("barely used", "mint", "like new", "almost new")):
        return "like_new"
    if any(k in low for k in ("scratch", "worn", "old", "fair", "scuff")):
        return "fair"
    return "good"


class FallbackProvider(AIProvider):
    name = "fallback_heuristic"

    def analyze_image(self, image_url: str | None, filename_hint: str = "") -> ListingDraftResult:
        hint_clean = re.sub(r"[_\-]+", " ", (filename_hint or "").rsplit(".", 1)[0]).strip()
        if not hint_clean and image_url:
            tail = image_url.split("?")[0].rstrip("/").split("/")[-1]
            hint_clean = re.sub(r"[_\-]+", " ", tail.rsplit(".", 1)[0]).strip()
        text = hint_clean or "Pre-owned community item"
        draft = self.draft_listing(text)
        draft.note = (
            "Generated using offline heuristic fallback because no external LLM vision API key "
            "(GEMINI_API_KEY / OPENAI_API_KEY) is configured. Review and edit before publishing."
        )
        return draft

    def draft_listing(self, rough_text: str) -> ListingDraftResult:
        cleaned = " ".join(rough_text.strip().split())
        cat = _infer_category(cleaned)
        cond = _infer_condition(cleaned)

        words = cleaned.split()
        title_words = [w.strip(".,!?") for w in words[:6] if w.strip(".,!?")]
        title = " ".join(title_words).title()[:80] or "Well-Kept Item"

        description = (
            f"{cleaned[0].upper() + cleaned[1:] if cleaned else 'Pre-owned item in working order.'} "
            f"Offered for cash-free barter in {cond.replace('_', ' ')} condition. "
            "Happy to share extra photos or meet in a public spot for inspection."
        )
        tags = list(dict.fromkeys([t for t in tokenize(cleaned) if len(t) >= 3][:6] + [cat.split("_")[0]]))
        wants = SUGGESTED_WANTS_BY_CAT.get(cat, SUGGESTED_WANTS_BY_CAT["other"])

        return ListingDraftResult(
            title=title,
            category=cat,
            condition_hint=cond,
            description=description,
            tags=tags,
            suggested_wants=wants,
            provider=self.name,
            note="Draft generated locally via keyword/category heuristics. Set GEMINI_API_KEY for full LLM writing.",
        )

    def estimate_value(
        self, *, title: str, category: str, condition: str, description: str, currency: str = "INR"
    ) -> ValuationResult:
        combined = f"{title} {description}".lower()
        low_base, high_base = BASE_VALUE_INR.get(category, BASE_VALUE_INR["other"])
        confidence = "low"
        matched_kw = None
        for kw, (lo, hi) in SPECIFIC_VALUES_INR.items():
            if kw in combined:
                low_base, high_base = lo, hi
                matched_kw = kw
                confidence = "medium"
                break

        mult = CONDITION_MULT.get(condition, 0.78)
        est_min = int(round((low_base * mult) / 100.0) * 100)
        est_max = int(round((high_base * mult) / 100.0) * 100)
        if est_max <= est_min:
            est_max = est_min + 500

        reason = (
            f"Heuristic band anchored on '{matched_kw}' category pricing adjusted for '{condition.replace('_', ' ')}' condition."
            if matched_kw
            else f"General category estimate for '{category.replace('_', ' ')}' in '{condition.replace('_', ' ')}' condition."
        )
        return ValuationResult(
            min_value=est_min,
            max_value=est_max,
            currency=currency.upper(),
            confidence=confidence,
            disclaimer=(
                "Indicative estimate only — Swapers and AI cannot guarantee an item's market value "
                "or automatically approve any trade. Agree on fairness directly with your partner."
            ),
            reasoning=reason,
            provider=self.name,
        )

    def explain_match(self, summary_facts: list[str]) -> str:
        if not summary_facts:
            return "Recommended based on mutual category, condition, and location compatibility."
        return " ".join(summary_facts[:3])

    def embed(self, text: str) -> list[float] | None:
        # Fallback relies on concept-expanded lexical similarity instead of remote vectors
        return None
