import hashlib
from uuid import UUID


def canonical_cycle_hash(listing_ids: list[UUID]) -> tuple[list[UUID], str]:
    """
    Rotate a directed cycle so the lexicographically smallest listing UUID is first,
    then compute a deterministic SHA-256 hash.
    Guarantees A->B->C->A, B->C->A->B, and C->A->B->C collapse to the same hash.
    """
    if not listing_ids:
        raise ValueError("Cycle cannot be empty")
    str_ids = [str(uid) for uid in listing_ids]
    min_idx = min(range(len(str_ids)), key=lambda i: str_ids[i])
    rotated_uuids = listing_ids[min_idx:] + listing_ids[:min_idx]
    rotated_strs = str_ids[min_idx:] + str_ids[:min_idx]
    digest = hashlib.sha256("|".join(rotated_strs).encode("utf-8")).hexdigest()
    return rotated_uuids, digest
