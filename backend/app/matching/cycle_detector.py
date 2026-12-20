"""
NetworkX-powered Multi-Person Barter Cycle Detection Engine (pure Python).

Models each available listing as a directed graph node (annotated with its owner_id)
so every directed edge uniquely specifies WHICH physical item moves to WHOM, while
enforcing the constraint that each user participates at most ONCE per cycle.
"""

from dataclasses import dataclass, field
import time
from uuid import UUID

import networkx as nx

from app.matching.direct_matcher import ListingCandidate, build_corpus, score_direction
from app.utils.hashing import canonical_cycle_hash

LENGTH_BONUS = {3: 1.0, 4: 0.8, 5: 0.6}


@dataclass(frozen=True)
class CycleEdgeInfo:
    offered_listing_id: UUID
    receives_listing_id: UUID
    giver_user_id: UUID
    receiver_user_id: UUID
    edge_score: float
    distance_km: float | None
    reason: str


@dataclass(frozen=True)
class DetectedCycle:
    canonical_hash: str
    listing_ids: list[UUID]
    edges: list[CycleEdgeInfo]
    cycle_length: int
    overall_score: float
    min_edge_score: float
    avg_edge_score: float
    value_fairness_score: float
    geo_score: float
    max_distance_km: float | None
    explanation: dict = field(default_factory=dict)


def _value_fairness(listings: list[ListingCandidate]) -> float:
    priced = [float(l.approx_value) for l in listings if l.approx_value is not None and l.approx_value > 0]
    if len(priced) < 2:
        return 0.72
    ratio = min(priced) / max(priced)
    # Mild square-root softening because multi-person trades allow broader indicative bands
    return round(min(1.0, ratio ** 0.7), 4)


def build_exchange_graph(
    listings: list[ListingCandidate],
    *,
    min_edge_score: float = 0.48,
    max_out_edges_per_node: int = 8,
    blocked_pairs: set[tuple[UUID, UUID]] | None = None,
    semantic_fn=None,
) -> nx.DiGraph:
    """
    Construct a sparse directed compatibility graph where edge (A -> B) means:
    'Item A satisfactorily fulfills what owner(B) wants in exchange for Item B.'
    """
    blocked = blocked_pairs or set()
    corpus = build_corpus(listings)
    graph = nx.DiGraph()

    for item in listings:
        graph.add_node(
            str(item.id),
            listing=item,
            owner_id=str(item.owner_id),
        )

    for offered in listings:
        outgoing: list[tuple[float, ListingCandidate, object]] = []
        for receiver in listings:
            if offered.id == receiver.id or offered.owner_id == receiver.owner_id:
                continue
            if (offered.owner_id, receiver.owner_id) in blocked or (receiver.owner_id, offered.owner_id) in blocked:
                continue

            directed = score_direction(offered, receiver, corpus, semantic_fn=semantic_fn)
            if receiver.wants and directed.similarity_score < 0.20:
                continue
            if directed.score >= min_edge_score:
                outgoing.append((directed.score, receiver, directed))

        # Sparse pruning: keep top-K strongest outgoing edges to prevent cycle explosion
        outgoing.sort(key=lambda tup: tup[0], reverse=True)
        for score, receiver, directed in outgoing[:max_out_edges_per_node]:
            graph.add_edge(
                str(offered.id),
                str(receiver.id),
                score=score,
                geo_score=directed.geo_score,
                distance_km=directed.distance_km,
                reason=directed.reasons[0] if directed.reasons else f"Compatible swap into {receiver.title}",
            )

    return graph


def detect_barter_cycles(
    listings: list[ListingCandidate],
    *,
    target_owner_id: UUID | None = None,
    min_length: int = 3,
    max_length: int = 5,
    min_edge_score: float = 0.48,
    max_out_edges_per_node: int = 8,
    max_raw_cycles: int = 250,
    max_results: int = 20,
    time_budget_sec: float = 2.0,
    blocked_pairs: set[tuple[UUID, UUID]] | None = None,
    semantic_fn=None,
) -> list[DetectedCycle]:
    """
    Detect, deduplicate, and rank 3-to-5-participant barter cycles using NetworkX.
    Uses `nx.simple_cycles(graph, length_bound=max_length)` with safety caps.
    """
    if len(listings) < min_length:
        return []

    graph = build_exchange_graph(
        listings,
        min_edge_score=min_edge_score,
        max_out_edges_per_node=max_out_edges_per_node,
        blocked_pairs=blocked_pairs,
        semantic_fn=semantic_fn,
    )
    if graph.number_of_edges() < min_length:
        return []

    listing_by_str = {str(item.id): item for item in listings}
    target_owner_str = str(target_owner_id) if target_owner_id else None

    seen_hashes: set[str] = set()
    detected: list[DetectedCycle] = []
    started = time.monotonic()
    raw_count = 0

    for raw_cycle in nx.simple_cycles(graph, length_bound=max_length):
        if time.monotonic() - started > time_budget_sec:
            break
        raw_count += 1
        if raw_count > max_raw_cycles:
            break

        k = len(raw_cycle)
        if k < min_length or k > max_length:
            continue

        # Enforce at most one listing per user in a cycle (no self-looping via 2 items)
        cycle_listings = [listing_by_str[nid] for nid in raw_cycle]
        owner_set = {str(item.owner_id) for item in cycle_listings}
        if len(owner_set) != k:
            continue

        if target_owner_str and target_owner_str not in owner_set:
            continue

        # Canonical rotation + SHA-256 hash deduplication
        rotated_ids, c_hash = canonical_cycle_hash([item.id for item in cycle_listings])
        if c_hash in seen_hashes:
            continue
        seen_hashes.add(c_hash)

        rotated_listings = [listing_by_str[str(uid)] for uid in rotated_ids]
        edges: list[CycleEdgeInfo] = []
        edge_scores: list[float] = []
        geo_scores: list[float] = []
        distances: list[float] = []

        for idx in range(k):
            src = rotated_listings[idx]
            dst = rotated_listings[(idx + 1) % k]
            data = graph.edges[str(src.id), str(dst.id)]
            e_score = float(data["score"])
            edge_scores.append(e_score)
            geo_scores.append(float(data["geo_score"]))
            if data["distance_km"] is not None:
                distances.append(float(data["distance_km"]))
            edges.append(
                CycleEdgeInfo(
                    offered_listing_id=src.id,
                    receives_listing_id=dst.id,
                    giver_user_id=src.owner_id,
                    receiver_user_id=dst.owner_id,
                    edge_score=e_score,
                    distance_km=data["distance_km"],
                    reason=data["reason"],
                )
            )

        min_edge = min(edge_scores)
        avg_edge = sum(edge_scores) / k
        avg_geo = sum(geo_scores) / k
        val_fair = _value_fairness(rotated_listings)
        len_bonus = LENGTH_BONUS.get(k, 0.5)

        overall = (
            0.35 * min_edge
            + 0.25 * avg_edge
            + 0.15 * val_fair
            + 0.15 * avg_geo
            + 0.10 * len_bonus
        )
        max_dist = max(distances) if distances else None

        chain_summary = " → ".join(item.title for item in rotated_listings) + f" → {rotated_listings[0].title}"
        detected.append(
            DetectedCycle(
                canonical_hash=c_hash,
                listing_ids=rotated_ids,
                edges=edges,
                cycle_length=k,
                overall_score=round(min(1.0, max(0.0, overall)), 4),
                min_edge_score=round(min_edge, 4),
                avg_edge_score=round(avg_edge, 4),
                value_fairness_score=round(val_fair, 4),
                geo_score=round(avg_geo, 4),
                max_distance_km=round(max_dist, 2) if max_dist is not None else None,
                explanation={
                    "summary": f"{k}-person cycle ({round(overall * 100)}% fit): {chain_summary}",
                    "reasons": [
                        f"Weakest swap compatibility: {round(min_edge * 100)}%",
                        f"Average compatibility across all {k} hops: {round(avg_edge * 100)}%",
                        f"Indicative value balance score: {round(val_fair * 100)}%",
                        f"Max handoff distance: {max_dist:.1f} km" if max_dist is not None else "City-based location match",
                    ],
                },
            )
        )

    detected.sort(key=lambda c: c.overall_score, reverse=True)
    return detected[:max_results]
