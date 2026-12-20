"""Direct 2-person barter matching engine (pure Python, zero DB dependencies)."""

from dataclasses import dataclass, field
import math
from uuid import UUID

from app.matching.geo import geo_compatibility
from app.matching.similarity import TfidfCorpus

CONDITION_RANK = {"fair": 1, "good": 2, "like_new": 3, "new": 4}

# Soft relatedness map so adjacent categories still earn partial credit
RELATED_CATEGORIES: dict[str, set[str]] = {
    "electronics": {"home_appliances", "musical_instruments", "toys_games"},
    "home_appliances": {"electronics", "furniture"},
    "books_education": {"toys_games", "other"},
    "musical_instruments": {"electronics"},
    "sports_fitness": {"clothing_accessories"},
    "clothing_accessories": {"sports_fitness"},
    "furniture": {"home_appliances"},
    "toys_games": {"electronics", "books_education"},
}

WEIGHT_SIM = 0.45
WEIGHT_CAT = 0.15
WEIGHT_GEO = 0.15
WEIGHT_VAL = 0.15
WEIGHT_COND = 0.10


@dataclass(frozen=True)
class WantCandidate:
    desired_title: str
    desired_category: str | None = None
    desired_description: str = ""
    min_condition: str | None = None
    approx_value_min: float | None = None
    approx_value_max: float | None = None


@dataclass(frozen=True)
class ListingCandidate:
    id: UUID
    owner_id: UUID
    title: str
    description: str
    category: str
    condition: str
    city: str
    approx_value: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    search_radius_km: int = 25
    tags: tuple[str, ...] = ()
    wants: tuple[WantCandidate, ...] = ()


@dataclass(frozen=True)
class DirectedScore:
    score: float
    similarity_score: float
    category_score: float
    geo_score: float
    value_score: float
    condition_score: float
    distance_km: float | None
    matched_want_title: str
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class MutualMatchResult:
    source_listing_id: UUID
    target_listing_id: UUID
    forward: DirectedScore
    reverse: DirectedScore
    mutual_score: float
    explanation: dict


def _category_score(item_cat: str, desired_cat: str | None) -> tuple[float, str]:
    if not desired_cat:
        return 0.55, "Category preference is flexible"
    if item_cat == desired_cat:
        return 1.0, f"Exact category match ({item_cat.replace('_', ' ')})"
    if desired_cat in RELATED_CATEGORIES.get(item_cat, set()):
        return 0.5, f"Related category ({item_cat.replace('_', ' ')})"
    return 0.0, "Different category"


def _condition_score(item_cond: str, min_cond: str | None) -> tuple[float, str]:
    if not min_cond:
        return 0.85, "No minimum condition required"
    item_r = CONDITION_RANK.get(item_cond, 2)
    min_r = CONDITION_RANK.get(min_cond, 1)
    if item_r >= min_r:
        return 1.0, f"Condition '{item_cond.replace('_', ' ')}' meets '{min_cond.replace('_', ' ')}+' requirement"
    if item_r == min_r - 1:
        return 0.5, f"Condition is one tier below preferred '{min_cond.replace('_', ' ')}'"
    return 0.2, f"Condition is below preferred '{min_cond.replace('_', ' ')}'"


def _value_score(val_a: float | None, val_b: float | None) -> tuple[float, str]:
    if val_a is None or val_b is None or val_a <= 0 or val_b <= 0:
        return 0.72, "Indicative value not provided by both sides"
    ratio = min(val_a, val_b) / max(val_a, val_b)
    pct_diff = round((1.0 - ratio) * 100)
    if pct_diff <= 15:
        return round(ratio, 4), f"Indicative values are closely aligned (~{pct_diff}% gap)"
    if pct_diff <= 35:
        return round(ratio, 4), f"Indicative values are moderately close (~{pct_diff}% gap)"
    return round(ratio, 4), f"Indicative value gap is ~{pct_diff}% (users decide fairness)"


def build_corpus(listings: list[ListingCandidate]) -> TfidfCorpus:
    docs: list[str] = []
    for item in listings:
        tag_text = " ".join(item.tags)
        docs.append(f"{item.title} {item.description} {tag_text}")
        for want in item.wants:
            docs.append(f"{want.desired_title} {want.desired_description}")
    return TfidfCorpus(docs)


def score_direction(
    offered: ListingCandidate,
    receiver: ListingCandidate,
    corpus: TfidfCorpus,
    *,
    semantic_fn=None,
) -> DirectedScore:
    """Score how strongly `offered` satisfies what `receiver`'s owner wants."""
    geo_s, dist_km, geo_reason = geo_compatibility(
        lat1=offered.latitude,
        lon1=offered.longitude,
        city1=offered.city,
        radius1_km=offered.search_radius_km,
        lat2=receiver.latitude,
        lon2=receiver.longitude,
        city2=receiver.city,
        radius2_km=receiver.search_radius_km,
    )
    val_s, val_reason = _value_score(offered.approx_value, receiver.approx_value)

    if not receiver.wants:
        # Open to offers: modest baseline so mutual matches still surface if other side wants strongly
        total = (
            WEIGHT_SIM * 0.45
            + WEIGHT_CAT * 0.55
            + WEIGHT_GEO * geo_s
            + WEIGHT_VAL * val_s
            + WEIGHT_COND * 0.8
        )
        return DirectedScore(
            score=round(total, 4),
            similarity_score=0.45,
            category_score=0.55,
            geo_score=geo_s,
            value_score=val_s,
            condition_score=0.8,
            distance_km=dist_km,
            matched_want_title="Open to offers",
            reasons=[
                f"{receiver.title} is open to general barter offers",
                geo_reason,
                val_reason,
            ],
        )

    offered_body = f"{offered.description} {' '.join(offered.tags)}"
    best: DirectedScore | None = None

    for want in receiver.wants:
        lexical_sim = corpus.similarity(
            offered.title, offered_body, want.desired_title, want.desired_description
        )
        sim_mode = "text"
        if semantic_fn is not None:
            sem_sim = semantic_fn(
                f"{offered.title}. {offered_body}",
                f"{want.desired_title}. {want.desired_description}",
            )
            if sem_sim is not None:
                # Blend lexical precision with semantic recall
                sim_s = round(min(1.0, max(0.0, 0.40 * lexical_sim + 0.60 * sem_sim)), 4)
                sim_mode = "semantic"
            else:
                sim_s = lexical_sim
        else:
            sim_s = lexical_sim

        cat_s, cat_reason = _category_score(offered.category, want.desired_category)
        cond_s, cond_reason = _condition_score(offered.condition, want.min_condition)

        total = (
            WEIGHT_SIM * sim_s
            + WEIGHT_CAT * cat_s
            + WEIGHT_GEO * geo_s
            + WEIGHT_VAL * val_s
            + WEIGHT_COND * cond_s
        )
        candidate = DirectedScore(
            score=round(min(1.0, max(0.0, total)), 4),
            similarity_score=sim_s,
            category_score=cat_s,
            geo_score=geo_s,
            value_score=val_s,
            condition_score=cond_s,
            distance_km=dist_km,
            matched_want_title=want.desired_title,
            reasons=[
                f"'{offered.title}' matches want '{want.desired_title}' ({round(sim_s * 100)}% {sim_mode} match)",
                cat_reason,
                cond_reason,
                geo_reason,
                val_reason,
            ],
        )
        if best is None or candidate.score > best.score:
            best = candidate

    assert best is not None
    return best


def compute_mutual_match(
    source: ListingCandidate,
    target: ListingCandidate,
    corpus: TfidfCorpus,
    *,
    min_direction_score: float = 0.42,
    min_mutual_score: float = 0.50,
    semantic_fn=None,
) -> MutualMatchResult | None:
    """
    Evaluate a 2-person mutual barter between `source` and `target`.
    Uses geometric mean sqrt(s(A->B) * s(B->A)) so one-sided matches are penalized.
    """
    if source.id == target.id or source.owner_id == target.owner_id:
        return None

    forward = score_direction(source, target, corpus, semantic_fn=semantic_fn)
    reverse = score_direction(target, source, corpus, semantic_fn=semantic_fn)

    if forward.score < min_direction_score or reverse.score < min_direction_score:
        return None

    mutual = round(math.sqrt(forward.score * reverse.score), 4)
    if mutual < min_mutual_score:
        return None

    pct = round(mutual * 100)
    explanation = {
        "summary": f"{pct}% mutual match: your '{source.title}' fits their want for '{forward.matched_want_title}', and their '{target.title}' fits your want for '{reverse.matched_want_title}'.",
        "reasons": list(
            dict.fromkeys(
                [
                    forward.reasons[0],
                    reverse.reasons[0],
                    forward.reasons[3] if len(forward.reasons) > 3 else forward.reasons[-2],
                    forward.reasons[-1],
                ]
            )
        ),
        "distance_km": forward.distance_km,
        "forward_want": forward.matched_want_title,
        "reverse_want": reverse.matched_want_title,
        "breakdown": {
            "forward": {
                "score": forward.score,
                "similarity": forward.similarity_score,
                "category": forward.category_score,
                "geo": forward.geo_score,
                "value": forward.value_score,
                "condition": forward.condition_score,
            },
            "reverse": {
                "score": reverse.score,
                "similarity": reverse.similarity_score,
                "category": reverse.category_score,
                "geo": reverse.geo_score,
                "value": reverse.value_score,
                "condition": reverse.condition_score,
            },
        },
    }

    return MutualMatchResult(
        source_listing_id=source.id,
        target_listing_id=target.id,
        forward=forward,
        reverse=reverse,
        mutual_score=mutual,
        explanation=explanation,
    )


def find_direct_matches_for_owner(
    owner_id: UUID,
    all_listings: list[ListingCandidate],
    *,
    min_direction_score: float = 0.42,
    min_mutual_score: float = 0.50,
    limit: int = 30,
    semantic_fn=None,
) -> list[MutualMatchResult]:
    corpus = build_corpus(all_listings)
    mine = [item for item in all_listings if item.owner_id == owner_id]
    others = [item for item in all_listings if item.owner_id != owner_id]

    results: list[MutualMatchResult] = []
    for src in mine:
        for tgt in others:
            res = compute_mutual_match(
                src,
                tgt,
                corpus,
                min_direction_score=min_direction_score,
                min_mutual_score=min_mutual_score,
                semantic_fn=semantic_fn,
            )
            if res is not None:
                results.append(res)

    results.sort(key=lambda r: r.mutual_score, reverse=True)
    return results[:limit]
