from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.db.base import Base
from app.models.listing import Listing
from app.models.profile import Profile
from app.models.trade import Trade
from app.schemas.trade import TradeCreate
from app.services import trade_service


def test_concurrent_accept_prevents_double_reservation(tmp_path):
    """
    Two trades compete for the exact same listing (B's headphones).
    Two threads call accept_trade simultaneously against a real file-backed DB.
    Invariant: EXACTLY ONE succeeds (200/confirmed), EXACTLY ONE fails (409 Conflict),
    and the contested listing is reserved exclusively by the winner.
    """
    db_file = tmp_path / "concurrency_test.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    user_a_id = UUID("aaaaaaaa-0000-0000-0000-000000000001")
    user_b_id = UUID("bbbbbbbb-0000-0000-0000-000000000002")
    user_c_id = UUID("cccccccc-0000-0000-0000-000000000003")

    with SessionMaker() as seed_db:
        user_a = Profile(id=user_a_id, display_name="User A", city="Bengaluru")
        user_b = Profile(id=user_b_id, display_name="User B", city="Bengaluru")
        user_c = Profile(id=user_c_id, display_name="User C", city="Bengaluru")
        seed_db.add_all([user_a, user_b, user_c])
        seed_db.flush()

        item_a = Listing(
            owner_id=user_a_id, title="Item A", description="Description for item A",
            category="electronics", condition="good", city="Bengaluru",
        )
        item_b = Listing(
            owner_id=user_b_id, title="Contested Item B", description="Description for item B",
            category="electronics", condition="good", city="Bengaluru",
        )
        item_c = Listing(
            owner_id=user_c_id, title="Item C", description="Description for item C",
            category="electronics", condition="good", city="Bengaluru",
        )
        seed_db.add_all([item_a, item_b, item_c])
        seed_db.commit()

        t1 = trade_service.create_trade(
            seed_db, user_a, TradeCreate(offered_listing_ids=[item_a.id], requested_listing_ids=[item_b.id])
        )
        t2 = trade_service.create_trade(
            seed_db, user_c, TradeCreate(offered_listing_ids=[item_c.id], requested_listing_ids=[item_b.id])
        )
        contested_id = item_b.id
        t1_id, t2_id = t1.id, t2.id

    def _accept_worker(trade_id: UUID) -> tuple[str, int]:
        with SessionMaker() as worker_db:
            responder = worker_db.get(Profile, user_b_id)
            assert responder is not None
            try:
                trade_service.accept_trade(worker_db, trade_id, responder)
                return ("confirmed", 200)
            except HTTPException as exc:
                return ("conflict", exc.status_code)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_accept_worker, t1_id)
        f2 = pool.submit(_accept_worker, t2_id)
        outcomes = [f1.result(), f2.result()]

    statuses = sorted(o[0] for o in outcomes)
    codes = sorted(o[1] for o in outcomes)
    assert statuses == ["confirmed", "conflict"], f"Unexpected outcomes: {outcomes}"
    assert codes == [200, 409], f"Unexpected HTTP codes: {outcomes}"

    with SessionMaker() as verify_db:
        contested = verify_db.get(Listing, contested_id)
        t1_row = verify_db.get(Trade, t1_id)
        t2_row = verify_db.get(Trade, t2_id)
        assert contested is not None and contested.status == "reserved"
        assert contested.reserved_by_trade_id in (t1_id, t2_id)
        final_pair = sorted([t1_row.status, t2_row.status])
        assert final_pair == ["cancelled", "confirmed"]
