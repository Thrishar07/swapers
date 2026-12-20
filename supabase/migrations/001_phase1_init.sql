-- ============================================================================
-- Swapers — Phase 1 Initial PostgreSQL Schema (Supabase)
-- Run this inside Supabase Dashboard -> SQL Editor (or via supabase CLI).
-- Safe to run once on a fresh project.
-- ============================================================================

-- Useful extensions
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Shared helper to auto-update updated_at columns
CREATE OR REPLACE FUNCTION public.handle_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$;

-- ============================================================================
-- 1. PROFILES (1-to-1 with auth.users)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.profiles (
    id                      UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    display_name            TEXT NOT NULL CHECK (char_length(trim(display_name)) BETWEEN 2 AND 80),
    bio                     TEXT DEFAULT '' CHECK (char_length(bio) <= 600),
    avatar_url              TEXT,
    city                    TEXT DEFAULT '' CHECK (char_length(city) <= 100),
    latitude                DOUBLE PRECISION CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    longitude               DOUBLE PRECISION CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
    contact_preference      TEXT NOT NULL DEFAULT 'in_app'
                            CHECK (contact_preference IN ('in_app', 'email', 'phone')),
    role                    TEXT NOT NULL DEFAULT 'user'
                            CHECK (role IN ('user', 'moderator', 'admin')),
    reputation_score        NUMERIC(3,2) NOT NULL DEFAULT 0.00
                            CHECK (reputation_score BETWEEN 0 AND 5),
    completed_trades_count  INTEGER NOT NULL DEFAULT 0 CHECK (completed_trades_count >= 0),
    phone_verified          BOOLEAN NOT NULL DEFAULT FALSE,
    is_suspended            BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_profiles_city ON public.profiles (LOWER(city));
CREATE INDEX IF NOT EXISTS idx_profiles_suspended ON public.profiles (is_suspended);

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON public.profiles;
CREATE TRIGGER trg_profiles_updated_at
    BEFORE UPDATE ON public.profiles
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- Automatically create a profile row whenever a new user signs up via Supabase Auth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (id, display_name, city)
    VALUES (
        NEW.id,
        COALESCE(
            NULLIF(trim(NEW.raw_user_meta_data ->> 'display_name'), ''),
            NULLIF(split_part(COALESCE(NEW.email, 'swaper'), '@', 1), ''),
            'Swaper'
        ),
        COALESCE(trim(NEW.raw_user_meta_data ->> 'city'), '')
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();

-- ============================================================================
-- 2. LISTINGS
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.listings (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id                UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    title                   TEXT NOT NULL CHECK (char_length(trim(title)) BETWEEN 3 AND 120),
    description             TEXT NOT NULL CHECK (char_length(trim(description)) BETWEEN 10 AND 3000),
    category                TEXT NOT NULL CHECK (
                                category IN (
                                    'electronics',
                                    'books_education',
                                    'clothing_accessories',
                                    'furniture',
                                    'sports_fitness',
                                    'home_appliances',
                                    'musical_instruments',
                                    'toys_games',
                                    'other'
                                )
                            ),
    condition               TEXT NOT NULL CHECK (condition IN ('new', 'like_new', 'good', 'fair')),
    status                  TEXT NOT NULL DEFAULT 'available'
                            CHECK (status IN ('available', 'reserved', 'traded', 'archived', 'removed')),
    approx_value            NUMERIC(12,2) CHECK (approx_value IS NULL OR approx_value >= 0),
    currency                CHAR(3) NOT NULL DEFAULT 'INR',
    city                    TEXT NOT NULL CHECK (char_length(trim(city)) BETWEEN 2 AND 100),
    latitude                DOUBLE PRECISION CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    longitude               DOUBLE PRECISION CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180),
    search_radius_km        INTEGER NOT NULL DEFAULT 25 CHECK (search_radius_km BETWEEN 1 AND 500),
    tags                    JSONB NOT NULL DEFAULT '[]'::jsonb,
    search_tsv              TSVECTOR,
    -- Reserved slot for Phase 2 atomic trade locking (FK added in Phase 2 migration)
    reserved_by_trade_id    UUID NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_listings_browse
    ON public.listings (status, category, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_listings_owner
    ON public.listings (owner_id, status);
CREATE INDEX IF NOT EXISTS idx_listings_city
    ON public.listings (LOWER(city));
CREATE INDEX IF NOT EXISTS idx_listings_geo
    ON public.listings (latitude, longitude)
    WHERE latitude IS NOT NULL AND longitude IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_listings_tsv
    ON public.listings USING GIN (search_tsv);
CREATE INDEX IF NOT EXISTS idx_listings_title_trgm
    ON public.listings USING GIN (title gin_trgm_ops);

CREATE OR REPLACE FUNCTION public.handle_listing_search_tsv()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.search_tsv :=
        setweight(to_tsvector('english', COALESCE(NEW.title, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(NEW.city, '')), 'C');
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_listings_tsv ON public.listings;
CREATE TRIGGER trg_listings_tsv
    BEFORE INSERT OR UPDATE OF title, description, city ON public.listings
    FOR EACH ROW EXECUTE FUNCTION public.handle_listing_search_tsv();

DROP TRIGGER IF EXISTS trg_listings_updated_at ON public.listings;
CREATE TRIGGER trg_listings_updated_at
    BEFORE UPDATE ON public.listings
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- ============================================================================
-- 3. LISTING IMAGES
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.listing_images (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id      UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    storage_path    TEXT NOT NULL,
    public_url      TEXT NOT NULL,
    sort_order      INTEGER NOT NULL DEFAULT 0 CHECK (sort_order >= 0),
    is_primary      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_listing_images_listing
    ON public.listing_images (listing_id, sort_order);

-- Guarantee at most ONE primary photo per listing
CREATE UNIQUE INDEX IF NOT EXISTS idx_listing_one_primary_image
    ON public.listing_images (listing_id)
    WHERE is_primary = TRUE;

-- ============================================================================
-- 4. WANTED PREFERENCES (what the owner wants in exchange for a listing)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.wanted_preferences (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    listing_id          UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    desired_title       TEXT NOT NULL CHECK (char_length(trim(desired_title)) BETWEEN 2 AND 120),
    desired_category    TEXT CHECK (
                            desired_category IS NULL OR desired_category IN (
                                'electronics',
                                'books_education',
                                'clothing_accessories',
                                'furniture',
                                'sports_fitness',
                                'home_appliances',
                                'musical_instruments',
                                'toys_games',
                                'other'
                            )
                        ),
    desired_description TEXT DEFAULT '' CHECK (char_length(desired_description) <= 500),
    min_condition       TEXT CHECK (
                            min_condition IS NULL OR min_condition IN ('new', 'like_new', 'good', 'fair')
                        ),
    approx_value_min    NUMERIC(12,2) CHECK (approx_value_min IS NULL OR approx_value_min >= 0),
    approx_value_max    NUMERIC(12,2) CHECK (approx_value_max IS NULL OR approx_value_max >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_wanted_value_range CHECK (
        approx_value_min IS NULL OR approx_value_max IS NULL OR approx_value_max >= approx_value_min
    )
);

CREATE INDEX IF NOT EXISTS idx_wanted_listing ON public.wanted_preferences (listing_id);
CREATE INDEX IF NOT EXISTS idx_wanted_category ON public.wanted_preferences (desired_category);

-- ============================================================================
-- 5. SAVED LISTINGS (Bookmarks)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.saved_listings (
    user_id     UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    listing_id  UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, listing_id)
);

CREATE INDEX IF NOT EXISTS idx_saved_user ON public.saved_listings (user_id, created_at DESC);

-- ============================================================================
-- 6. ROW LEVEL SECURITY (RLS)
-- FastAPI uses the server DB connection, while direct browser access to
-- Supabase is strictly locked down with RLS policies below.
-- ============================================================================
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.listing_images ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.wanted_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_listings ENABLE ROW LEVEL SECURITY;

-- Profiles: public read, self update (cannot change role or suspension status!)
CREATE POLICY "Profiles are publicly viewable"
    ON public.profiles FOR SELECT USING (true);

CREATE POLICY "Users can update own safe profile fields"
    ON public.profiles FOR UPDATE
    USING (auth.uid() = id)
    WITH CHECK (
        auth.uid() = id
        AND role = (SELECT p.role FROM public.profiles p WHERE p.id = auth.uid())
        AND is_suspended = (SELECT p.is_suspended FROM public.profiles p WHERE p.id = auth.uid())
    );

-- Listings: available listings public, owners see & manage their own
CREATE POLICY "Available listings are publicly viewable"
    ON public.listings FOR SELECT
    USING (status = 'available' OR owner_id = auth.uid());

CREATE POLICY "Users can create own listings"
    ON public.listings FOR INSERT
    WITH CHECK (owner_id = auth.uid());

CREATE POLICY "Owners can update own listings"
    ON public.listings FOR UPDATE
    USING (owner_id = auth.uid())
    WITH CHECK (owner_id = auth.uid());

-- Images & Wanted Preferences follow listing visibility/ownership
CREATE POLICY "Images visible with listing"
    ON public.listing_images FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.listings l
            WHERE l.id = listing_id AND (l.status = 'available' OR l.owner_id = auth.uid())
        )
    );

CREATE POLICY "Owners manage listing images"
    ON public.listing_images FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM public.listings l
            WHERE l.id = listing_id AND l.owner_id = auth.uid()
        )
    );

CREATE POLICY "Wanted prefs visible with listing"
    ON public.wanted_preferences FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.listings l
            WHERE l.id = listing_id AND (l.status = 'available' OR l.owner_id = auth.uid())
        )
    );

CREATE POLICY "Owners manage wanted prefs"
    ON public.wanted_preferences FOR ALL
    USING (
        EXISTS (
            SELECT 1 FROM public.listings l
            WHERE l.id = listing_id AND l.owner_id = auth.uid()
        )
    );

-- Saved listings: strictly private to owner
CREATE POLICY "Users manage own bookmarks"
    ON public.saved_listings FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

-- ============================================================================
-- 7. SUPABASE STORAGE BUCKETS & POLICIES
-- ============================================================================
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    ('listing-images', 'listing-images', true, 5242880, ARRAY['image/jpeg', 'image/png', 'image/webp']),
    ('avatars', 'avatars', true, 2097152, ARRAY['image/jpeg', 'image/png', 'image/webp'])
ON CONFLICT (id) DO NOTHING;

-- Public read access for marketplace photos and avatars
CREATE POLICY "Public read listing images"
    ON storage.objects FOR SELECT
    USING (bucket_id IN ('listing-images', 'avatars'));

-- Authenticated users can only upload inside their own "{user_id}/" folder
CREATE POLICY "Users upload own images"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id IN ('listing-images', 'avatars')
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

CREATE POLICY "Users update own images"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id IN ('listing-images', 'avatars')
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

CREATE POLICY "Users delete own images"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id IN ('listing-images', 'avatars')
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
