# Swapers — Production Deployment & Demo Guide

## Current Deployment Status
All production artifacts (`backend/Dockerfile`, `render.yaml`, `frontend/vercel.json`, and sequential SQL migrations `001`–`005`) are ready and locally verified. **Live cloud deployment has not been executed from this sandbox** because external Supabase, Render, Vercel, and Gemini credentials are not connected.

---

## Step 1: Supabase Production Setup
1. Create a Supabase project at https://supabase.com.
2. Open **SQL Editor** and run migrations in exact order:
   1. `supabase/migrations/001_phase1_init.sql`
   2. `supabase/migrations/002_phase2_matching_trades.sql`
   3. `supabase/migrations/003_phase3_cycles.sql`
   4. `supabase/migrations/004_phase4_ai.sql`
   5. `supabase/migrations/005_phase5_comms_trust_admin.sql`
3. Under **Authentication → URL Configuration**:
   - Set **Site URL** to your Vercel domain (e.g., `https://swapers.vercel.app`).
   - Add Redirect URL: `https://swapers.vercel.app/auth/callback`.
4. To promote your own account to admin, run once in SQL Editor:
   ```sql
   UPDATE public.profiles SET role = 'admin' WHERE display_name = 'Your Name';
   ```
5. *(Optional)* Enable SMS OTP under **Authentication → Providers → Phone** (Twilio/MessageBird) to complete live SMS phone verification codes.

## Step 2: Deploy FastAPI Backend (Render)
1. Push this monorepo to GitHub.
2. In Render, choose **New → Blueprint** and select this repo (reads `render.yaml`).
3. Configure secrets in Render Dashboard:
   - `DATABASE_URL` = `postgresql+psycopg://...` (use Supabase **IPv4 Session Pooler** URI!)
   - `SUPABASE_URL` = `https://<project>.supabase.co`
   - `SUPABASE_JWT_SECRET` (or `SUPABASE_JWKS_URL`)
   - `CORS_ORIGINS` = `https://swapers.vercel.app`
   - `GEMINI_API_KEY` *(optional — app falls back gracefully if blank)*
4. Confirm `https://<your-render-url>/api/v1/health` returns `{"status":"ok","database":"connected"}`.

## Step 3: Deploy Next.js Frontend (Vercel)
1. Import the GitHub repo in Vercel and set **Root Directory** = `frontend`.
2. Add environment variables:
   - `NEXT_PUBLIC_SUPABASE_URL`
   - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-url>/api/v1` (or set `BACKEND_INTERNAL_URL` to proxy through Vercel)
3. Deploy and verify sign-in, photo upload, marketplace browse, matching, cycles, and chat.

---

## 5-Minute Portfolio Demo Script
1. **Landing Page (`/`):** Walk through direct mutual match & interactive 3-person `Aarav → Ananya → Meera → Aarav` cycle.
2. **Marketplace (`/marketplace`):** Filter by category, search `"keyboard"`, inspect item details & safety notice.
3. **AI Listing Assistant (`/listings/new`):** Type `"barely used casio guitar amp works great"` → click **Draft listing** + **Estimate value** to show structured fields and uncertainty disclaimer.
4. **Direct Matching (`/dashboard/matches`):** Show `93%` mutual match with geometric-mean score breakdown and Haversine distance.
5. **Counter-Offer & Atomic Reservation (`/dashboard/trades/[id]`):** Propose → counter → accept (shows locked reservation) → confirm both handoffs → leave a 5-star review.
6. **Multi-Person Cycle Engine (`/dashboard/cycles`):** Click **Discover cycles**, open the SVG directed graph, invite participants, show unanimous approval requirement, and open the group chat!
7. **Admin Dashboard (`/admin`):** Show category bar analytics, resolve a reported listing, and toggle user suspension.
