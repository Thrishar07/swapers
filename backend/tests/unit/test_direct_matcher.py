from uuid import uuid4

from app.matching.direct_matcher import (
    ListingCandidate,
    WantCandidate,
    build_corpus,
    compute_mutual_match,
    find_direct_matches_for_owner,
    score_direction,
)
from app.matching.geo import geo_compatibility, haversine_km


def test_haversine_distance_accuracy():
    # Indiranagar (12.9784, 77.6408) -> Koramangala (12.9352, 77.6245) ~5.1 km
    d_blr = haversine_km(12.9784, 77.6408, 12.9352, 77.6245)
    assert 4.0 <= d_blr <= 6.5

    # Bengaluru -> Mumbai ~840 km
    d_inter = haversine_km(12.9716, 77.5946, 19.0760, 72.8777)
    assert 800 <= d_inter <= 900


def test_geo_fallback_same_vs_different_city():
    s_same, d_same, reason_same = geo_compatibility(
        lat1=None, lon1=None, city1="Bengaluru", radius1_km=20,
        lat2=None, lon2=None, city2="bengaluru", radius2_km=20,
    )
    s_diff, d_diff, _ = geo_compatibility(
        lat1=None, lon1=None, city1="Bengaluru", radius1_km=20,
        lat2=None, lon2=None, city2="Mumbai", radius2_km=20,
    )
    assert d_same is None and d_diff is None
    assert s_same > s_diff
    assert "Same city" in reason_same


def test_mutual_match_accepts_compatible_pair_with_explanations():
    user_a, user_b = uuid4(), uuid4()
    keyboard = ListingCandidate(
        id=uuid4(),
        owner_id=user_a,
        title="Custom 75% Mechanical Keyboard",
        description="Tactile switches with green keycaps and coiled cable.",
        category="electronics",
        condition="like_new",
        city="Bengaluru",
        latitude=12.9784,
        longitude=77.6408,
        approx_value=6500,
        tags=("keyboard", "mechanical"),
        wants=(
            WantCandidate(
                desired_title="Wireless Headphones",
                desired_category="electronics",
                min_condition="good",
            ),
        ),
    )
    headphones = ListingCandidate(
        id=uuid4(),
        owner_id=user_b,
        title="Matte Charcoal Wireless Headphones",
        description="Active noise cancelling over-ear wireless headphones.",
        category="electronics",
        condition="good",
        city="Bengaluru",
        latitude=12.9352,
        longitude=77.6245,
        approx_value=7000,
        tags=("headphones", "audio"),
        wants=(
            WantCandidate(
                desired_title="Mechanical Keyboard",
                desired_category="electronics",
                min_condition="good",
            ),
        ),
    )
    corpus = build_corpus([keyboard, headphones])
    res = compute_mutual_match(keyboard, headphones, corpus)
    assert res is not None
    assert res.mutual_score >= 0.70
    assert res.explanation["distance_km"] is not None
    assert "mutual match" in res.explanation["summary"].lower()
    assert len(res.explanation["reasons"]) >= 3


def test_geometric_mean_rejects_one_sided_match():
    user_a, user_b = uuid4(), uuid4()
    # A has headphones and wants a textbook; B has an acoustic guitar and wants headphones
    headphones = ListingCandidate(
        id=uuid4(),
        owner_id=user_a,
        title="Sony Wireless Headphones",
        description="Noise cancelling studio headphones.",
        category="electronics",
        condition="like_new",
        city="Bengaluru",
        approx_value=12000,
        wants=(WantCandidate(desired_title="Algorithms Textbook", desired_category="books_education"),),
    )
    guitar = ListingCandidate(
        id=uuid4(),
        owner_id=user_b,
        title="Yamaha Acoustic Guitar",
        description="Six string spruce wood guitar with padded bag.",
        category="musical_instruments",
        condition="good",
        city="Bengaluru",
        approx_value=11000,
        wants=(WantCandidate(desired_title="Wireless Headphones", desired_category="electronics"),),
    )
    corpus = build_corpus([headphones, guitar])
    fwd = score_direction(headphones, guitar, corpus)
    rev = score_direction(guitar, headphones, corpus)
    assert fwd.score > 0.70
    assert rev.score < 0.45
    assert compute_mutual_match(headphones, guitar, corpus) is None


def test_same_owner_items_never_match():
    owner = uuid4()
    a = ListingCandidate(
        id=uuid4(), owner_id=owner, title="Mechanical Keyboard", description="Desk keyboard",
        category="electronics", condition="good", city="Pune",
        wants=(WantCandidate(desired_title="Wireless Mouse", desired_category="electronics"),),
    )
    b = ListingCandidate(
        id=uuid4(), owner_id=owner, title="Wireless Mouse", description="Ergonomic mouse",
        category="electronics", condition="good", city="Pune",
        wants=(WantCandidate(desired_title="Mechanical Keyboard", desired_category="electronics"),),
    )
    assert find_direct_matches_for_owner(owner, [a, b]) == []
