# Swapers — AI-Powered Barter Marketplace

> *"Your unused things. Someone else's next favorite thing."*

Swapers is a full-stack, community-based barter marketplace where users exchange unused belongings **without spending money** — featuring **direct 1-to-1 mutual matching**, **NetworkX graph-based multi-person barter cycles (`A → B → C → A`)**, an **AI listing & valuation assistant**, **real-time chat**, **trust & safety moderation**, and an **RBAC-protected admin dashboard**.

---

## Architecture Overview

```mermaid
flowchart TD
    User["User (Web / Tablet / Mobile)"] --> NextJS["Next.js 16 Frontend (App Router, TypeScript, Tailwind CSS v4)"]
    NextJS -- "Auth & Session" --> Auth["Supabase Auth (JWT HS256 / JWKS)"]
    NextJS -- "Direct Image Uploads" --> Storage["Supabase Storage (RLS-scoped)"]
    NextJS -- "Realtime Chat & Alerts" --> Realtime["Supabase Realtime"]
    NextJS -- "REST API (/api/v1)" --> FastAPI["FastAPI Backend (Python 3.12, SQLAlchemy 2.0, Pydantic v2)"]
    FastAPI --> Matching["Matching Engine (TF-IDF + Haversine + Geometric Mean + NetworkX Cycles)"]
    FastAPI --> AI["AI Service Adapter (Gemini REST API + Smart Offline Fallback)"]
    FastAPI --> DB[("PostgreSQL (Supabase) / SQLite Local Dev")]
    AI --> Gemini["Google Gemini API (optional)"]
```

## Database ER Summary

Migrations live in `supabase/migrations/` and should be applied in order:
1. `001_phase1_init.sql` — `profiles`, `listings`, `listing_images`, `wanted_preferences`, `saved_listings`, full-text search trigger, Storage buckets & RLS.
2. `002_phase2_matching_trades.sql` — `direct_matches`, `trades`, `trade_items`, `trade_offers`, `notifications`, `listings.reserved_by_trade_id` FK & RLS.
3. `003_phase3_cycles.sql` — `barter_cycles`, `barter_cycle_participants`, `trades.cycle_id` FK & RLS.
4. `004_phase4_ai.sql` — `ai_valuation`, portable `embedding_json`, optional `pgvector` HNSW SQL instructions.
5. `005_phase5_comms_trust_admin.sql` — `conversations`, `conversation_participants`, `messages`, `reviews`, `user_blocks`, `reports`, Realtime publication & RLS.

---

## All Implemented Features (Phases 1–6)

- **Core Marketplace (Phase 1):** Supabase Auth (register, login, email verification callback, password reset), profiles with RBAC self-promotion protection, listing CRUD with direct Storage multi-photo uploads, wanted-item preferences, live search/category/condition/city/value filters, bookmarks, and public profile pages.
- **Direct Barter Matching & Trades (Phase 2):** Pure-Python TF-IDF cosine + lexical similarity, Haversine distance decay, **geometric-mean mutual scoring** (rejects one-sided swaps), human-readable explanations, multi-item proposals, turn-enforced counter-offers, **atomic deadlock-free item reservation** (`SELECT ... FOR UPDATE` on Postgres + conditional atomic `UPDATE`), auto-cancel of competing trades, cancel-release, and two-party handoff completion.
- **Multi-Person Barter Cycles (Phase 3):** NetworkX `DiGraph` engine detecting **3–5 participant cycles**, top-K sparse edge pruning, minimum similarity edge guard, blocked-user exclusion, **canonical rotation + SHA-256 hash deduplication**, multi-factor cycle ranking, unanimous-approval-only confirmation, 72h expiry handling, atomic reservation, group chat launch, and custom interactive **SVG circular graph visualization** (`/dashboard/cycles`, `/dashboard/cycles/[id]`).
- **AI-Powered Features (Phase 4):** Swappable `AIProvider` adapter (Google Gemini REST API + deterministic offline `FallbackProvider` with concept-expanded semantic similarity), rough-text → structured listing draft, image identification fallback, indicative value ranges with uncertainty disclaimers, and semantic recommendations wired into **both** direct and multi-person matching.
- **Communication, Trust & Admin (Phase 5):** 1:1, trade, and cycle group chats (`/dashboard/messages`) with Supabase Realtime + polling fallback, notifications bell & center (`/dashboard/notifications`), post-swap ratings & reviews with automatic reputation averaging, report user/listing, block user, optional phone metadata, and RBAC-protected Admin dashboard (`/admin`) with stats, category analytics, moderation queue, and user suspension.
- **Hardening, Tests & Deploy Configs (Phase 6):** 23 automated unit, integration, concurrency, and RBAC security tests; Next.js production build verified across all 20 routes; `backend/Dockerfile`, `render.yaml`, `frontend/vercel.json` (with security headers), and complete deployment guide in [docs/DEMO_AND_DEPLOYMENT.md](docs/DEMO_AND_DEPLOYMENT.md).

---

## Local Setup & Run Commands

### 1. Backend (FastAPI)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Optional: set Supabase Postgres URI & GEMINI_API_KEY
python scripts/seed_demo.py      # Seeds 4 demo users & 5 showcase items into local SQLite DB
uvicorn app.main:app --reload --port 8000
```
- Interactive OpenAPI docs: `http://localhost:8000/docs`
- Run full test suite: `.venv/bin/pytest -v` (**23/23 passing**)

### 2. Frontend (Next.js)
```bash
cd frontend
npm install
cp .env.example .env.local       # Set NEXT_PUBLIC_SUPABASE_URL & NEXT_PUBLIC_SUPABASE_ANON_KEY
npm run dev
```
Open `http://localhost:3000`. Note: Next.js automatically proxies `/api/v1/*` to `http://127.0.0.1:8000/api/v1/*` in local dev to eliminate CORS preflights.

---

## Resume-Ready Project Description

> **Swapers — AI-Powered Barter Marketplace** | *Next.js, TypeScript, Tailwind CSS, FastAPI, Python, NetworkX, PostgreSQL, Supabase, Gemini API*
> - Architected a cash-free full-stack barter marketplace supporting both 1-to-1 mutual swaps and **graph-based 3–5 participant barter cycles** (`A → B → C → A`) using **NetworkX** directed graphs, top-K edge pruning, canonical SHA-256 cycle deduplication, and multi-factor fairness ranking.
> - Engineered a concurrency-safe trade & reservation engine combining **deadlock-free sorted row locking (`SELECT ... FOR UPDATE`)** and conditional atomic updates inside transactions, automatically cancelling competing proposals and preventing double-booking (verified with multi-threaded concurrency tests).
> - Integrated a provider-agnostic **AI assistant** (Gemini API with offline heuristic & concept-expansion fallback) for listing drafting, photo identification, indicative valuation ranges, and semantic similarity wired into both direct and multi-person matching.
> - Built real-time 1:1, trade, and group cycle messaging, ratings/reviews, blocking/reporting, notification center, JWT (`HS256`/`JWKS`) auth, RLS-scoped Supabase Storage, and an **RBAC-protected admin moderation dashboard**.
