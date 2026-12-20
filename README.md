# Swapers — AI-Powered Barter Marketplace

> *"Your unused things. Someone else's next favorite thing."*

Swapers is a community-based barter marketplace where people exchange unused belongings **without spending money**—supporting both **1-to-1 direct swaps** and **graph-based multi-person barter cycles** (`A → B → C → A`).

---

## Development Status

- [x] **Architecture & System Plan** (Approved)
- [x] **Phase 1 — Foundation & Core Marketplace**
- [x] **Phase 2 — Direct Barter Matching & Trade Workflow** (Current)
- [ ] **Phase 3 — Multi-Person Barter Cycles (NetworkX)**
- [ ] **Phase 4 — AI Integration (Vision, Drafts, Embeddings, Valuation)**
- [ ] **Phase 5 — Real-Time Chat, Trust & Safety, Admin Dashboard**
- [ ] **Phase 6 — E2E Testing, Optimization & Deployment**

---

## Monorepo Structure

```text
swapers/
├── frontend/     # Next.js (App Router, TypeScript, Tailwind CSS, Lucide)
├── backend/      # FastAPI (Python 3.12, SQLAlchemy 2.0, Pydantic v2, pytest)
└── supabase/     # PostgreSQL schema migrations & RLS policies
```

---

## Quick Start (Phase 1)

### 1. Set up Supabase (Database, Auth & Storage)
1. Create a free project at [supabase.com](https://supabase.com).
2. Open **SQL Editor** → paste and run `supabase/migrations/001_phase1_init.sql`.
   - Creates `profiles`, `listings`, `listing_images`, `wanted_preferences`, and `saved_listings`
   - Adds full-text search trigger (`search_tsv`), auto-profile creation trigger on signup, RLS policies, and `listing-images` / `avatars` Storage buckets
3. Copy from **Project Settings → API & Database**:
   - Project URL
   - `anon` public key
   - JWT Secret (or JWKS URL for newer ES256 projects)
   - PostgreSQL connection URI (Pooler URI recommended)

### 2. Run the FastAPI Backend
```bash
cd swapers/backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Fill in DATABASE_URL, SUPABASE_URL, and JWT secret/JWKS
uvicorn app.main:app --reload --port 8000
```
- Interactive API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

**Run local SQLite demo without Supabase (quick preview):**
In `backend/.env`, set `DATABASE_URL=sqlite:///./swapers_dev.db`, then:
```bash
python scripts/seed_demo.py
uvicorn app.main:app --reload --port 8000
```

**Run backend API tests:**
```bash
cd swapers/backend
.venv/bin/pytest -v
```

### 3. Run the Next.js Frontend
```bash
cd swapers/frontend
npm install
cp .env.example .env.local       # Fill in NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY, NEXT_PUBLIC_API_URL
npm run dev
```
Open `http://localhost:3000`.

---

## Phase 1 Implemented Features

- **Database Schema & Security:** Full PostgreSQL migration with constraints, trigram & full-text indexes, RLS policies, and user-scoped Supabase Storage rules.
- **Authentication:** Signup (with email verification callback), sign in, sign out, password reset, and Next.js protected route middleware. Backend verifies Supabase JWTs (`HS256` + `JWKS`).
- **Profiles:** Private settings editing (name, bio, city, avatar upload, contact preference) with strict schema blocking `role` / `reputation_score` self-promotion, plus public profile pages.
- **Listings & Discovery:** Create/edit/archive listings, multiple photo uploads directly to Supabase Storage, multiple wanted-item preferences, live marketplace search/filters (category, condition, city, max value, sort), pagination, item details gallery, and bookmarks.
- **Automated Tests:** Integration suite verifying health, JWT auth rejection, suspended account blocking, RBAC self-promotion prevention, listing CRUD, filters, IDOR protection, bookmarks, and Pydantic validation.

## Phase 2 Implemented Features

- **Database Migration:** `supabase/migrations/002_phase2_matching_trades.sql` adds `direct_matches`, `trades`, `trade_items`, `trade_offers`, `notifications`, RLS policies, and wires the `listings.reserved_by_trade_id` FK.
- **Direct Barter Matching Engine (`backend/app/matching/`):** Modular pure-Python TF-IDF cosine + lexical coverage similarity, Haversine distance scoring (with city fallback), category/condition/value weights, **geometric-mean mutual score** (penalizes one-sided matches), and human-readable explanations.
- **Trade Workflow & Concurrency Safety:** Propose swap, counter-offers with turn enforcement, atomic accept & reservation (sorted `SELECT ... FOR UPDATE` on PostgreSQL + conditional `UPDATE ... WHERE status='available' AND reserved_by_trade_id IS NULL`), auto-cancellation of competing trades, reject, withdraw, cancel with reservation release, and two-party handoff completion.
- **Notifications:** In-app alerts for new high-scoring matches (deduplicated) and trade events, wired into the navbar bell dropdown.
- **Frontend Pages:** `/dashboard/matches`, `/dashboard/trades`, `/dashboard/trades/[id]`, live `Propose a swap` modal on item detail pages, and live counts on `/dashboard`.
- **Automated Tests:** 15 passing tests covering unit matching math, full trade lifecycle integration, and multi-threaded concurrent reservation safety (`backend/.venv/bin/pytest -v`).

