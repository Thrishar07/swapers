from uuid import uuid4

from app.matching.cycle_detector import detect_barter_cycles
from app.matching.direct_matcher import ListingCandidate, WantCandidate
from app.utils.hashing import canonical_cycle_hash


def _item(owner_id, title, desc, cat, val, want_title, want_cat, lat=12.97, lon=77.59):
    return ListingCandidate(
        id=uuid4(),
        owner_id=owner_id,
        title=title,
        description=desc,
        category=cat,
        condition="like_new",
        city="Bengaluru",
        latitude=lat,
        longitude=lon,
        approx_value=val,
        wants=(WantCandidate(desired_title=want_title, desired_category=want_cat),),
    )


def test_canonical_cycle_hash_is_rotation_invariant():
    a, b, c = uuid4(), uuid4(), uuid4()
    _, h1 = canonical_cycle_hash([a, b, c])
    _, h2 = canonical_cycle_hash([b, c, a])
    _, h3 = canonical_cycle_hash([c, a, b])
    assert h1 == h2 == h3

    # Reverse direction is a different directed exchange cycle!
    _, h_rev = canonical_cycle_hash([a, c, b])
    assert h_rev != h1


def test_detects_3_person_cycle_without_duplicates():
    ua, ub, uc = uuid4(), uuid4(), uuid4()
    bike = _item(ua, "Forest Green Bicycle", "Commuter steel bicycle", "sports_fitness", 18000, "Laptop", "electronics")
    laptop = _item(ub, "Aluminum 14 Laptop", "Lightweight coding laptop", "electronics", 26000, "Mirrorless Camera", "electronics")
    camera = _item(uc, "Mirrorless Camera", "Retro mirrorless camera lens", "electronics", 24000, "Bicycle", "sports_fitness")

    cycles = detect_barter_cycles([bike, laptop, camera], target_owner_id=ua)
    assert len(cycles) == 1
    c = cycles[0]
    assert c.cycle_length == 3
    assert c.overall_score >= 0.60
    assert len(c.edges) == 3
    assert "3-person cycle" in c.explanation["summary"]


def test_detects_4_person_cycle_and_respects_blocked_pairs():
    u1, u2, u3, u4 = uuid4(), uuid4(), uuid4(), uuid4()
    items = [
        _item(u1, "Acoustic Guitar", "Spruce guitar", "musical_instruments", 9000, "Headphones", "electronics"),
        _item(u2, "Wireless Headphones", "ANC headphones", "electronics", 9500, "Keyboard", "electronics"),
        _item(u3, "Mechanical Keyboard", "Tactile keyboard", "electronics", 8500, "Study Desk", "furniture"),
        _item(u4, "Oak Study Desk", "Wooden desk", "furniture", 9200, "Acoustic Guitar", "musical_instruments"),
    ]
    cycles = detect_barter_cycles(items, min_length=3, max_length=5)
    assert len(cycles) == 1
    assert cycles[0].cycle_length == 4

    # Block u1 <-> u2 -> breaks the 4-person cycle completely
    blocked = {(u1, u2)}
    assert detect_barter_cycles(items, blocked_pairs=blocked) == []


def test_cycle_excludes_same_user_appearing_twice():
    # User A owns BOTH guitar and desk! A -> B -> A2 -> C -> A should be rejected
    ua, ub, uc = uuid4(), uuid4(), uuid4()
    guitar = _item(ua, "Acoustic Guitar", "Wood guitar", "musical_instruments", 9000, "Headphones", "electronics")
    hp = _item(ub, "Wireless Headphones", "ANC headphones", "electronics", 9000, "Study Desk", "furniture")
    desk = _item(ua, "Wooden Study Desk", "Compact desk", "furniture", 9000, "Camera", "electronics")
    cam = _item(uc, "Mirrorless Camera", "Sharp camera", "electronics", 9000, "Acoustic Guitar", "musical_instruments")

    cycles = detect_barter_cycles([guitar, hp, desk, cam], min_length=3, max_length=5)
    assert cycles == []
