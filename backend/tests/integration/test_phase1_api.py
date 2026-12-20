from tests.conftest import SUSPENDED_ID, USER_A_ID, USER_B_ID, auth_headers


def _sample_listing(title: str = "Keychron Mechanical Keyboard", category: str = "electronics", value: float = 6500):
    return {
        "title": title,
        "description": "Gently used tactile mechanical keyboard with green keycaps and coiled cable.",
        "category": category,
        "condition": "like_new",
        "approx_value": value,
        "currency": "INR",
        "city": "Bengaluru",
        "search_radius_km": 15,
        "tags": ["Keyboard", "Mechanical", " Desk "],
        "wanted_preferences": [
            {
                "desired_title": "Wireless Over-Ear Headphones",
                "desired_category": "electronics",
                "desired_description": "Noise cancelling preferred",
                "min_condition": "good",
            }
        ],
        "images": [
            {
                "storage_path": f"{USER_A_ID}/keyboard.jpg",
                "public_url": "https://example.supabase.co/storage/v1/object/public/listing-images/keyboard.jpg",
                "sort_order": 0,
                "is_primary": True,
            }
        ],
    }


def test_health_endpoint(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_auth_required_and_expired_rejected(client):
    assert client.get("/api/v1/profiles/me").status_code == 401
    expired = client.get("/api/v1/profiles/me", headers=auth_headers(USER_A_ID, expired=True))
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_suspended_account_blocked(client):
    res = client.get("/api/v1/profiles/me", headers=auth_headers(SUSPENDED_ID))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ACCOUNT_SUSPENDED"


def test_profile_update_cannot_self_promote_role(client):
    res = client.patch(
        "/api/v1/profiles/me",
        headers=auth_headers(USER_A_ID),
        json={"bio": "Love swapping books and gadgets.", "role": "admin", "reputation_score": 5.0},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["bio"] == "Love swapping books and gadgets."
    assert body["role"] == "user"
    assert body["reputation_score"] == 0.0


def test_listing_crud_search_filter_and_idor_protection(client):
    # Create listing as User A
    create_res = client.post(
        "/api/v1/listings",
        headers=auth_headers(USER_A_ID),
        json=_sample_listing(),
    )
    assert create_res.status_code == 201
    created = create_res.json()
    listing_id = created["id"]
    assert created["tags"] == ["keyboard", "mechanical", "desk"]
    assert len(created["wanted_preferences"]) == 1
    assert len(created["images"]) == 1
    assert created["images"][0]["is_primary"] is True

    # Create a second listing as User B in another category
    b_res = client.post(
        "/api/v1/listings",
        headers=auth_headers(USER_B_ID),
        json={
            "title": "Forest Green Commuter Bicycle",
            "description": "Steel frame city bicycle with leather saddle, serviced recently.",
            "category": "sports_fitness",
            "condition": "good",
            "approx_value": 14000,
            "city": "Pune",
            "wanted_preferences": [{"desired_title": "Mirrorless Camera"}],
        },
    )
    assert b_res.status_code == 201

    # Public browse with filters & search
    all_res = client.get("/api/v1/listings")
    assert all_res.status_code == 200
    assert all_res.json()["total"] == 2

    q_res = client.get("/api/v1/listings", params={"q": "keyboard", "category": "electronics"})
    assert q_res.status_code == 200
    assert q_res.json()["total"] == 1
    assert q_res.json()["items"][0]["id"] == listing_id

    city_res = client.get("/api/v1/listings", params={"city": "pune"})
    assert city_res.json()["total"] == 1

    # Sort by value ascending
    asc_res = client.get("/api/v1/listings", params={"sort": "value_asc"})
    assert asc_res.json()["items"][0]["approx_value"] == 6500

    # IDOR check: User B must NOT be allowed to edit or delete User A's listing
    forbid_edit = client.patch(
        f"/api/v1/listings/{listing_id}",
        headers=auth_headers(USER_B_ID),
        json={"title": "Hijacked Title"},
    )
    assert forbid_edit.status_code == 403

    forbid_del = client.delete(f"/api/v1/listings/{listing_id}", headers=auth_headers(USER_B_ID))
    assert forbid_del.status_code == 403

    # Owner edit & wanted replacement
    edit_res = client.patch(
        f"/api/v1/listings/{listing_id}",
        headers=auth_headers(USER_A_ID),
        json={"title": "Custom Cream Mechanical Keyboard"},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["title"] == "Custom Cream Mechanical Keyboard"

    want_res = client.put(
        f"/api/v1/listings/{listing_id}/wanted",
        headers=auth_headers(USER_A_ID),
        json=[
            {"desired_title": "Sony WH-1000XM5", "desired_category": "electronics"},
            {"desired_title": "Acoustic Guitar", "desired_category": "musical_instruments"},
        ],
    )
    assert want_res.status_code == 200
    assert len(want_res.json()["wanted_preferences"]) == 2

    # Bookmark workflow as User B
    assert client.post(f"/api/v1/saved/{listing_id}", headers=auth_headers(USER_B_ID)).status_code == 204
    saved_res = client.get("/api/v1/saved", headers=auth_headers(USER_B_ID))
    assert saved_res.status_code == 200
    assert len(saved_res.json()) == 1
    assert saved_res.json()[0]["is_saved"] is True

    # Browse as User B reflects is_saved=True
    browse_b = client.get("/api/v1/listings", params={"q": "Custom"}, headers=auth_headers(USER_B_ID))
    assert browse_b.json()["items"][0]["is_saved"] is True

    # Remove bookmark
    assert client.delete(f"/api/v1/saved/{listing_id}", headers=auth_headers(USER_B_ID)).status_code == 204
    assert client.get("/api/v1/saved", headers=auth_headers(USER_B_ID)).json() == []

    # Owner delete (soft delete -> hidden from public browse)
    assert client.delete(f"/api/v1/listings/{listing_id}", headers=auth_headers(USER_A_ID)).status_code == 204
    assert client.get(f"/api/v1/listings/{listing_id}").status_code == 404


def test_validation_rejects_bad_category_and_value_range(client):
    bad = _sample_listing(category="real_estate")
    res = client.post("/api/v1/listings", headers=auth_headers(USER_A_ID), json=bad)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_range = _sample_listing()
    bad_range["wanted_preferences"] = [
        {"desired_title": "Tablet", "approx_value_min": 9000, "approx_value_max": 3000}
    ]
    res2 = client.post("/api/v1/listings", headers=auth_headers(USER_A_ID), json=bad_range)
    assert res2.status_code == 422
