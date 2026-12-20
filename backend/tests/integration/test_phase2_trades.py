from uuid import UUID

from tests.conftest import USER_A_ID, USER_B_ID, auth_headers

USER_C_ID = UUID("44444444-4444-4444-4444-444444444444")


def _create_listing(client, user_id, title, desc, category, value, want_title, want_cat="electronics", city="Bengaluru"):
    res = client.post(
        "/api/v1/listings",
        headers=auth_headers(user_id),
        json={
            "title": title,
            "description": desc,
            "category": category,
            "condition": "like_new",
            "approx_value": value,
            "city": city,
            "latitude": 12.9716,
            "longitude": 77.5946,
            "wanted_preferences": [{"desired_title": want_title, "desired_category": want_cat}],
        },
    )
    assert res.status_code == 201
    return res.json()


def test_direct_match_recompute_and_notifications_dedup(client):
    kb = _create_listing(
        client, USER_A_ID, "Custom Mechanical Keyboard",
        "Tactile mechanical keyboard with coiled cable.", "electronics", 6500, "Wireless Headphones"
    )
    hp = _create_listing(
        client, USER_B_ID, "Matte Wireless Headphones",
        "Active noise cancelling wireless headphones.", "electronics", 6800, "Mechanical Keyboard"
    )

    recomp = client.post("/api/v1/matches/direct/recompute", headers=auth_headers(USER_A_ID))
    assert recomp.status_code == 200
    body = recomp.json()
    assert body["matches_found"] == 1
    assert body["notifications_created"] == 1
    match = body["items"][0]
    assert match["source_listing_id"] == kb["id"]
    assert match["target_listing_id"] == hp["id"]
    assert match["mutual_score"] >= 0.70
    assert "summary" in match["explanation"]

    # Second recompute must NOT create duplicate notifications
    recomp2 = client.post("/api/v1/matches/direct/recompute", headers=auth_headers(USER_A_ID))
    assert recomp2.status_code == 200
    assert recomp2.json()["notifications_created"] == 0

    notif_res = client.get("/api/v1/notifications", headers=auth_headers(USER_A_ID))
    assert notif_res.status_code == 200
    assert notif_res.json()["unread_count"] == 1

    # IDOR check: User B cannot mark User A's notification read
    nid = notif_res.json()["items"][0]["id"]
    assert client.patch(f"/api/v1/notifications/{nid}/read", headers=auth_headers(USER_B_ID)).status_code == 404

    assert client.patch(f"/api/v1/notifications/{nid}/read", headers=auth_headers(USER_A_ID)).status_code == 200
    assert client.get("/api/v1/notifications", headers=auth_headers(USER_A_ID)).json()["unread_count"] == 0


def test_full_trade_negotiation_counter_accept_cancel_and_complete(client):
    kb = _create_listing(
        client, USER_A_ID, "Mechanical Keyboard", "Clean tactile keyboard.", "electronics", 6500, "Headphones"
    )
    mouse = _create_listing(
        client, USER_A_ID, "Ergonomic Wireless Mouse", "Barely used productivity mouse.", "electronics", 2500, "Stand"
    )
    hp = _create_listing(
        client, USER_B_ID, "Wireless Headphones", "Noise cancelling headphones.", "electronics", 8500, "Keyboard"
    )
    # Create User C via JWT auto-profile creation
    c_item = _create_listing(
        client, USER_C_ID, "Desk Lamp", "Minimal warm LED desk lamp.", "furniture", 6500, "Headphones"
    )

    # Self-trade blocked
    self_res = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [kb["id"]], "requested_listing_ids": [mouse["id"]]},
    )
    assert self_res.status_code == 400

    # Propose A -> B
    t_res = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={
            "offered_listing_ids": [kb["id"]],
            "requested_listing_ids": [hp["id"]],
            "message": "Happy to meet in Indiranagar!",
        },
    )
    assert t_res.status_code == 201
    trade = t_res.json()
    tid = trade["id"]
    assert trade["status"] == "pending"
    assert trade["current_turn_user_id"] == str(USER_B_ID)

    # Duplicate proposal blocked
    dup_res = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [kb["id"]], "requested_listing_ids": [hp["id"]]},
    )
    assert dup_res.status_code == 409

    # Initiator cannot accept their own offer
    assert client.post(f"/api/v1/trades/{tid}/accept", headers=auth_headers(USER_A_ID)).status_code == 409

    # Competing trade C -> B (requests same headphones hp)
    comp_res = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_C_ID),
        json={"offered_listing_ids": [c_item["id"]], "requested_listing_ids": [hp["id"]]},
    )
    assert comp_res.status_code == 201
    comp_tid = comp_res.json()["id"]

    # B sends a counter-offer asking for keyboard + mouse
    cnt_res = client.post(
        f"/api/v1/trades/{tid}/counter",
        headers=auth_headers(USER_B_ID),
        json={
            "offered_listing_ids": [hp["id"]],
            "requested_listing_ids": [kb["id"], mouse["id"]],
            "message": "Could you include the mouse too?",
        },
    )
    assert cnt_res.status_code == 200
    assert cnt_res.json()["status"] == "negotiating"
    assert cnt_res.json()["current_turn_user_id"] == str(USER_A_ID)
    assert len(cnt_res.json()["offers"]) == 2

    # A accepts counter-offer -> items reserved & competing trade C->B auto-cancelled!
    acc_res = client.post(f"/api/v1/trades/{tid}/accept", headers=auth_headers(USER_A_ID))
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == "confirmed"

    # Competing trade must now be cancelled
    comp_after = client.get(f"/api/v1/trades/{comp_tid}", headers=auth_headers(USER_C_ID))
    assert comp_after.json()["status"] == "cancelled"

    # Reserved items cannot be edited
    edit_blocked = client.patch(
        f"/api/v1/listings/{hp['id']}",
        headers=auth_headers(USER_B_ID),
        json={"title": "Edited While Reserved"},
    )
    assert edit_blocked.status_code == 409

    # Cancel confirmed trade -> releases items back to available
    cancel_res = client.post(f"/api/v1/trades/{tid}/cancel", headers=auth_headers(USER_B_ID))
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert client.get(f"/api/v1/listings/{hp['id']}").json()["status"] == "available"

    # Re-propose, accept, and complete handoff by BOTH parties
    t2_res = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [kb["id"]], "requested_listing_ids": [hp["id"]]},
    )
    assert t2_res.status_code == 201
    t2_id = t2_res.json()["id"]
    assert client.post(f"/api/v1/trades/{t2_id}/accept", headers=auth_headers(USER_B_ID)).status_code == 200

    # First handoff confirm -> still confirmed
    c1 = client.post(
        f"/api/v1/trades/{t2_id}/complete",
        headers=auth_headers(USER_A_ID),
        json={"meetup_location": "Third Wave Coffee, Indiranagar"},
    )
    assert c1.status_code == 200
    assert c1.json()["status"] == "confirmed"
    assert c1.json()["initiator_confirmed_handoff"] is True

    # Second handoff confirm -> completed! Listings marked traded & trade counts incremented
    c2 = client.post(f"/api/v1/trades/{t2_id}/complete", headers=auth_headers(USER_B_ID))
    assert c2.status_code == 200
    assert c2.json()["status"] == "completed"

    prof_a = client.get(f"/api/v1/profiles/{USER_A_ID}").json()
    prof_b = client.get(f"/api/v1/profiles/{USER_B_ID}").json()
    assert prof_a["completed_trades_count"] == 1
    assert prof_b["completed_trades_count"] == 1

    # Listings are now traded (hidden from public browse)
    assert client.get(f"/api/v1/listings/{kb['id']}").status_code == 404
    assert client.get(f"/api/v1/listings/{hp['id']}").status_code == 404


def test_reject_and_withdraw_rules(client):
    kb = _create_listing(client, USER_A_ID, "Keychron Keyboard", "Clean board", "electronics", 5000, "Headphones")
    hp = _create_listing(client, USER_B_ID, "Bose Headphones", "Clean audio", "electronics", 5000, "Keyboard")

    t1 = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [kb["id"]], "requested_listing_ids": [hp["id"]]},
    ).json()["id"]

    # Recipient cannot withdraw; sender cannot reject
    assert client.post(f"/api/v1/trades/{t1}/withdraw", headers=auth_headers(USER_B_ID)).status_code == 403
    assert client.post(f"/api/v1/trades/{t1}/reject", headers=auth_headers(USER_A_ID)).status_code == 409

    # Sender withdraws cleanly
    assert client.post(f"/api/v1/trades/{t1}/withdraw", headers=auth_headers(USER_A_ID)).json()["status"] == "cancelled"

    # Re-propose and recipient rejects cleanly
    t2 = client.post(
        "/api/v1/trades",
        headers=auth_headers(USER_A_ID),
        json={"offered_listing_ids": [kb["id"]], "requested_listing_ids": [hp["id"]]},
    ).json()["id"]
    rej = client.post(f"/api/v1/trades/{t2}/reject", headers=auth_headers(USER_B_ID), json={"reason": "Already traded offline"})
    assert rej.status_code == 200
    assert rej.json()["status"] == "cancelled"
