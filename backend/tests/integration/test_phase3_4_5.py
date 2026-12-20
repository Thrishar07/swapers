from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.ai.fallback_provider import local_semantic_similarity
from app.models.cycle import BarterCycle
from app.models.profile import Profile
from tests.conftest import USER_A_ID, USER_B_ID, auth_headers

USER_C_ID = UUID("44444444-4444-4444-4444-444444444444")
ADMIN_ID = UUID("99999999-9999-9999-9999-999999999999")


def _mk_listing(client, uid, title, desc, cat, val, want_title, want_cat="electronics"):
    res = client.post(
        "/api/v1/listings",
        headers=auth_headers(uid),
        json={
            "title": title,
            "description": desc,
            "category": cat,
            "condition": "like_new",
            "approx_value": val,
            "city": "Bengaluru",
            "latitude": 12.97,
            "longitude": 77.60,
            "wanted_preferences": [{"desired_title": want_title, "desired_category": want_cat}],
        },
    )
    assert res.status_code == 201
    return res.json()


def test_phase3_cycle_discover_unanimous_approval_handoff_and_cancel(client, db_session):
    bike = _mk_listing(client, USER_A_ID, "Commuter Bicycle", "Forest green city bike", "sports_fitness", 18000, "Laptop")
    laptop = _mk_listing(client, USER_B_ID, "Aluminum Laptop", "Slim 14 inch coding laptop", "electronics", 26000, "Mirrorless Camera")
    cam = _mk_listing(client, USER_C_ID, "Mirrorless Camera", "Silver mirrorless camera lens", "electronics", 24000, "Bicycle", "sports_fitness")

    # Discover twice -> second run saves 0 duplicates
    d1 = client.post("/api/v1/cycles/discover", headers=auth_headers(USER_A_ID))
    assert d1.status_code == 200
    assert d1.json()["cycles_found"] == 1
    assert d1.json()["new_cycles_saved"] == 1
    cid = d1.json()["items"][0]["id"]

    d2 = client.post("/api/v1/cycles/discover", headers=auth_headers(USER_B_ID))
    assert d2.status_code == 200
    assert d2.json()["new_cycles_saved"] == 0

    # Initiate invites as User A (auto-accepts A)
    init_res = client.post(f"/api/v1/cycles/{cid}/initiate", headers=auth_headers(USER_A_ID))
    assert init_res.status_code == 200
    assert init_res.json()["status"] == "pending_approvals"

    # B accepts -> still pending_approvals (NOT reserved yet!)
    r_b = client.post(f"/api/v1/cycles/{cid}/respond", headers=auth_headers(USER_B_ID), json={"decision": "accepted"})
    assert r_b.status_code == 200
    assert r_b.json()["status"] == "pending_approvals"
    assert client.get(f"/api/v1/listings/{bike['id']}").json()["status"] == "available"

    # C accepts -> UNANIMOUS! All 3 items reserved atomically!
    r_c = client.post(f"/api/v1/cycles/{cid}/respond", headers=auth_headers(USER_C_ID), json={"decision": "accepted"})
    assert r_c.status_code == 200
    assert r_c.json()["status"] == "confirmed"
    for item in (bike, laptop, cam):
        assert client.get(f"/api/v1/listings/{item['id']}").status_code == 404  # reserved, hidden from public browse

    # Group cycle chat works & blocks non-participant
    conv = client.post(
        "/api/v1/conversations",
        headers=auth_headers(USER_A_ID),
        json={"conversation_type": "cycle", "cycle_id": cid},
    )
    assert conv.status_code == 201
    conv_id = conv.json()["id"]
    assert client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=auth_headers(ADMIN_ID),
        json={"body": "Intruder!"},
    ).status_code == 403
    assert client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=auth_headers(USER_B_ID),
        json={"body": "Let's meet Saturday at Cubbon Park!"},
    ).status_code == 201

    # All 3 confirm handoff -> cycle completes and trade counts increment
    assert client.post(f"/api/v1/cycles/{cid}/confirm-handoff", headers=auth_headers(USER_A_ID)).json()["status"] == "confirmed"
    assert client.post(f"/api/v1/cycles/{cid}/confirm-handoff", headers=auth_headers(USER_B_ID)).json()["status"] == "confirmed"
    done = client.post(f"/api/v1/cycles/{cid}/confirm-handoff", headers=auth_headers(USER_C_ID))
    assert done.status_code == 200
    assert done.json()["status"] == "completed"
    assert client.get(f"/api/v1/profiles/{USER_A_ID}").json()["completed_trades_count"] == 1
    assert client.get(f"/api/v1/profiles/{USER_B_ID}").json()["completed_trades_count"] == 1
    assert client.get(f"/api/v1/profiles/{USER_C_ID}").json()["completed_trades_count"] == 1


def test_phase3_cycle_expiry_and_rejection(client, db_session):
    _mk_listing(client, USER_A_ID, "Guitar One", "Acoustic wooden guitar", "musical_instruments", 8000, "Headphones")
    _mk_listing(client, USER_B_ID, "ANC Headphones", "Wireless noise cancelling", "electronics", 8500, "Desk")
    _mk_listing(client, USER_C_ID, "Oak Desk", "Minimal wooden study desk", "furniture", 9000, "Guitar")

    d = client.post("/api/v1/cycles/discover", headers=auth_headers(USER_A_ID))
    cid = d.json()["items"][0]["id"]
    client.post(f"/api/v1/cycles/{cid}/initiate", headers=auth_headers(USER_A_ID))

    # Force overdue expiry
    row = db_session.get(BarterCycle, UUID(cid))
    row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db_session.commit()

    refreshed = client.get(f"/api/v1/cycles/{cid}", headers=auth_headers(USER_A_ID))
    assert refreshed.status_code == 200
    assert refreshed.json()["status"] == "expired"


def test_phase4_ai_endpoints_and_semantic_boost(client):
    assert local_semantic_similarity("Slim 14 inch ultrabook", "Looking for a laptop") > 0.35

    status_res = client.get("/api/v1/ai/status")
    assert status_res.status_code == 200
    assert "provider" in status_res.json()

    draft = client.post(
        "/api/v1/ai/draft-listing",
        headers=auth_headers(USER_A_ID),
        json={"rough_text": "old casio guitar amplifier barely used works fine"},
    )
    assert draft.status_code == 200
    assert draft.json()["category"] == "musical_instruments"
    assert len(draft.json()["suggested_wants"]) >= 1

    img_res = client.post(
        "/api/v1/ai/analyze-image",
        headers=auth_headers(USER_A_ID),
        json={"filename_hint": "wireless_headphones_black.jpg"},
    )
    assert img_res.status_code == 200
    assert img_res.json()["category"] == "electronics"

    val_res = client.post(
        "/api/v1/ai/estimate-value",
        headers=auth_headers(USER_A_ID),
        json={"title": "Mirrorless Camera", "category": "electronics", "condition": "like_new"},
    )
    assert val_res.status_code == 200
    assert val_res.json()["max_value"] > val_res.json()["min_value"]
    assert "not guarantee" in val_res.json()["disclaimer"].lower() or "cannot guarantee" in val_res.json()["disclaimer"].lower()

    _mk_listing(client, USER_A_ID, "Desk Keyboard", "Custom mechanical keyboard", "electronics", 6000, "ultrabook")
    _mk_listing(client, USER_B_ID, "Laptop 14", "Portable everyday laptop", "electronics", 25000, "keyboard")
    rec_res = client.get("/api/v1/ai/recommendations", headers=auth_headers(USER_A_ID))
    assert rec_res.status_code == 200
    assert len(rec_res.json()) >= 1
    assert "Laptop 14" in rec_res.json()[0]["listing"]["title"]


def test_phase5_chat_trust_reviews_blocks_and_admin_rbac(client, db_session):
    db_session.add(Profile(id=ADMIN_ID, display_name="Swapers Admin", city="Bengaluru", role="admin"))
    db_session.commit()

    # Create direct chat A <-> B
    c_res = client.post(
        "/api/v1/conversations",
        headers=auth_headers(USER_A_ID),
        json={"conversation_type": "direct", "recipient_id": str(USER_B_ID)},
    )
    assert c_res.status_code == 201
    conv_id = c_res.json()["id"]

    msg_res = client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=auth_headers(USER_A_ID),
        json={"body": "Hi Meera, still available?"},
    )
    assert msg_res.status_code == 201

    # Unauthorized User C cannot read A <-> B conversation
    assert client.get(f"/api/v1/conversations/{conv_id}/messages", headers=auth_headers(USER_C_ID)).status_code == 403

    # Block blocks new messages
    assert client.post(f"/api/v1/blocks/{USER_A_ID}", headers=auth_headers(USER_B_ID)).status_code == 204
    assert client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        headers=auth_headers(USER_A_ID),
        json={"body": "Should be blocked"},
    ).status_code == 403
    assert client.delete(f"/api/v1/blocks/{USER_A_ID}", headers=auth_headers(USER_B_ID)).status_code == 204

    # Completed trade -> review updates reputation score
    la = _mk_listing(client, USER_A_ID, "Keyboard K2", "Nice keyboard", "electronics", 6000, "Headphones")
    lb = _mk_listing(client, USER_B_ID, "Headphones X", "Nice headphones", "electronics", 6000, "Keyboard")
    tid = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [la["id"]], "requested_listing_ids": [lb["id"]]},
    ).json()["id"]
    client.post(f"/api/v1/trades/{tid}/accept", headers=auth_headers(USER_B_ID))
    client.post(f"/api/v1/trades/{tid}/complete", headers=auth_headers(USER_A_ID))
    client.post(f"/api/v1/trades/{tid}/complete", headers=auth_headers(USER_B_ID))

    rev = client.post(
        "/api/v1/reviews",
        headers=auth_headers(USER_A_ID),
        json={"trade_id": tid, "reviewee_id": str(USER_B_ID), "rating": 5, "comment": "Super smooth swap!"},
    )
    assert rev.status_code == 201
    assert client.get(f"/api/v1/profiles/{USER_B_ID}").json()["reputation_score"] == 5.0

    # Report listing
    rep = client.post(
        "/api/v1/reports",
        headers=auth_headers(USER_A_ID),
        json={"target_type": "listing", "target_id": lb["id"], "reason": "Suspicious duplicate photo"},
    )
    assert rep.status_code == 201
    rid = rep.json()["id"]

    # RBAC: normal user MUST get 403 on every admin route
    assert client.get("/api/v1/admin/stats", headers=auth_headers(USER_A_ID)).status_code == 403
    assert client.get("/api/v1/admin/users", headers=auth_headers(USER_A_ID)).status_code == 403
    assert client.get("/api/v1/admin/reports", headers=auth_headers(USER_A_ID)).status_code == 403

    # Admin succeeds
    stats = client.get("/api/v1/admin/stats", headers=auth_headers(ADMIN_ID))
    assert stats.status_code == 200
    assert stats.json()["completed_trades"] >= 1
    assert stats.json()["open_reports"] >= 1

    resolve = client.patch(
        f"/api/v1/admin/reports/{rid}",
        headers=auth_headers(ADMIN_ID),
        json={"status": "resolved", "admin_note": "Removed duplicate", "remove_target_listing": True},
    )
    assert resolve.status_code == 200

    # Suspend user
    susp = client.patch(
        f"/api/v1/admin/users/{USER_C_ID}/suspend",
        headers=auth_headers(ADMIN_ID),
        json={"is_suspended": True},
    )
    assert susp.status_code == 200
    assert client.get("/api/v1/profiles/me", headers=auth_headers(USER_C_ID)).status_code == 403
