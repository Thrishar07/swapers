"""
Seed script for Swapers Phase 1 local SQLite demo testing.
NOTE: On Supabase PostgreSQL, profiles reference auth.users, so create real
accounts via the UI signup page (or Supabase Dashboard) before inserting listings.

Run from backend/:
    python scripts/seed_demo.py
"""
import sys
from pathlib import Path
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.listing import Listing, ListingImage, WantedPreference
from app.models.profile import Profile

DEMO_USERS = [
    (UUID("10000000-0000-0000-0000-000000000001"), "Aarav Sharma", "Bengaluru", "Product designer swapping desk gear."),
    (UUID("10000000-0000-0000-0000-000000000002"), "Meera Nair", "Bengaluru", "Audio nerd and weekend photographer."),
    (UUID("10000000-0000-0000-0000-000000000003"), "Rohan Verma", "Bengaluru", "Cyclist upgrading his home setup."),
    (UUID("10000000-0000-0000-0000-000000000004"), "Ananya Patel", "Mumbai", "CS student trading study gear & laptops."),
]

DEMO_LISTINGS = [
    {
        "id": UUID("20000000-0000-0000-0000-000000000001"),
        "owner_id": DEMO_USERS[0][0],
        "title": "Custom 75% Mechanical Keyboard",
        "description": "Cream and forest green PBT keycaps, hot-swappable tactile switches, coiled aviator cable included. Barely used for 3 months.",
        "category": "electronics",
        "condition": "like_new",
        "approx_value": 6500,
        "city": "Bengaluru",
        "latitude": 12.9784,
        "longitude": 77.6408,
        "image": "/images/swapers_keyboard.jpg",
        "tags": ["keyboard", "mechanical", "desk setup"],
        "wants": [("Wireless Headphones", "electronics")],
    },
    {
        "id": UUID("20000000-0000-0000-0000-000000000002"),
        "owner_id": DEMO_USERS[1][0],
        "title": "Matte Charcoal Wireless Headphones",
        "description": "Over-ear active noise-cancelling headphones with 30-hour battery life and carrying pouch. Clean ear cushions.",
        "category": "electronics",
        "condition": "good",
        "approx_value": 7000,
        "city": "Bengaluru",
        "latitude": 12.9352,
        "longitude": 77.6245,
        "image": "/images/swapers_headphones.jpg",
        "tags": ["headphones", "wireless", "audio"],
        "wants": [("Mechanical Keyboard", "electronics")],
    },
    {
        "id": UUID("20000000-0000-0000-0000-000000000003"),
        "owner_id": DEMO_USERS[2][0],
        "title": "Forest Green Commuter Bicycle",
        "description": "Steel-frame city bicycle with brown leather saddle and rear rack. Recently tuned, ideal for daily campus or office rides.",
        "category": "sports_fitness",
        "condition": "good",
        "approx_value": 16000,
        "city": "Bengaluru",
        "latitude": 12.9121,
        "longitude": 77.6446,
        "image": "/images/swapers_bicycle.jpg",
        "tags": ["bicycle", "commuter", "cycling"],
        "wants": [("Laptop for Coding", "electronics")],
    },
    {
        "id": UUID("20000000-0000-0000-0000-000000000004"),
        "owner_id": DEMO_USERS[3][0],
        "title": "Slim Aluminum 14-inch Laptop",
        "description": "Lightweight everyday ultrabook, 16GB RAM, 512GB SSD, healthy battery cycle count. Comes with original USB-C charger.",
        "category": "electronics",
        "condition": "like_new",
        "approx_value": 34000,
        "city": "Bengaluru",
        "latitude": 12.9279,
        "longitude": 77.6271,
        "image": "/images/swapers_laptop.jpg",
        "tags": ["laptop", "ultrabook", "student"],
        "wants": [("Mirrorless Camera", "electronics")],
    },
    {
        "id": UUID("20000000-0000-0000-0000-000000000005"),
        "owner_id": DEMO_USERS[1][0],
        "title": "Silver Mirrorless Camera + Prime Lens",
        "description": "Compact retro mirrorless body paired with a sharp 35mm f/2 prime lens, strap, and spare battery. Ready for travel photography.",
        "category": "electronics",
        "condition": "like_new",
        "approx_value": 32000,
        "city": "Bengaluru",
        "latitude": 12.9352,
        "longitude": 77.6245,
        "image": "/images/swapers_camera.jpg",
        "tags": ["camera", "mirrorless", "photography"],
        "wants": [("City Bicycle", "sports_fitness")],
    },
]


def main() -> None:
    settings = get_settings()
    if not settings.is_sqlite:
        print("Skipping auto-seed on PostgreSQL because profiles.id references auth.users.")
        print("Create users via Supabase Auth first, then seed listings via the app or API.")
        return

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for uid, name, city, bio in DEMO_USERS:
            if not db.get(Profile, uid):
                db.add(Profile(id=uid, display_name=name, city=city, bio=bio, reputation_score=4.8, completed_trades_count=3))
        db.flush()

        for entry in DEMO_LISTINGS:
            if db.get(Listing, entry["id"]):
                continue
            item = Listing(
                id=entry["id"],
                owner_id=entry["owner_id"],
                title=entry["title"],
                description=entry["description"],
                category=entry["category"],
                condition=entry["condition"],
                approx_value=entry["approx_value"],
                city=entry["city"],
                latitude=entry.get("latitude"),
                longitude=entry.get("longitude"),
                tags=entry["tags"],
            )
            db.add(item)
            db.flush()
            db.add(
                ListingImage(
                    listing_id=item.id,
                    storage_path=f"demo/{item.id}.jpg",
                    public_url=entry["image"],
                    sort_order=0,
                    is_primary=True,
                )
            )
            for want_title, want_cat in entry["wants"]:
                db.add(
                    WantedPreference(
                        listing_id=item.id,
                        desired_title=want_title,
                        desired_category=want_cat,
                    )
                )
        db.commit()
        print("Seeded 4 demo profiles and 5 showcase listings into local SQLite database.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
