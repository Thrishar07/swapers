-- ============================================================================
-- Swapers — Phase 2 Migration: Direct Matching, Trades & Notifications
-- Run in Supabase Dashboard -> SQL Editor AFTER 001_phase1_init.sql.
-- ============================================================================

-- ============================================================================
-- 1. DIRECT MATCHES (cached scored 2-person mutual barter recommendations)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.direct_matches (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_listing_id   UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    target_listing_id   UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    forward_score       REAL NOT NULL CHECK (forward_score BETWEEN 0 AND 1),
    reverse_score       REAL NOT NULL CHECK (reverse_score BETWEEN 0 AND 1),
    mutual_score        REAL NOT NULL CHECK (mutual_score BETWEEN 0 AND 1),
    explanation         JSONB NOT NULL DEFAULT '{}'::jsonb,
    computed_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_direct_match_distinct CHECK (source_listing_id <> target_listing_id),
    CONSTRAINT uq_direct_match_pair UNIQUE (source_listing_id, target_listing_id)
);

CREATE INDEX IF NOT EXISTS idx_direct_matches_source
    ON public.direct_matches (source_listing_id, mutual_score DESC);
CREATE INDEX IF NOT EXISTS idx_direct_matches_target
    ON public.direct_matches (target_listing_id, mutual_score DESC);

-- ============================================================================
-- 2. TRADES (direct trades in Phase 2; cycle_id reserved for Phase 3)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.trades (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trade_type                  TEXT NOT NULL DEFAULT 'direct'
                                CHECK (trade_type IN ('direct', 'cycle')),
    cycle_id                    UUID NULL,
    initiator_id                UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    responder_id                UUID NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    status                      TEXT NOT NULL DEFAULT 'pending'
                                CHECK (status IN ('pending', 'negotiating', 'accepted', 'confirmed', 'completed', 'cancelled', 'expired')),
    current_turn_user_id        UUID NULL REFERENCES public.profiles(id) ON DELETE SET NULL,
    initiator_confirmed_handoff BOOLEAN NOT NULL DEFAULT FALSE,
    responder_confirmed_handoff BOOLEAN NOT NULL DEFAULT FALSE,
    meetup_location             TEXT NULL CHECK (meetup_location IS NULL OR char_length(meetup_location) <= 250),
    meetup_at                   TIMESTAMPTZ NULL,
    expires_at                  TIMESTAMPTZ NULL,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_direct_trade_distinct_users CHECK (
        trade_type <> 'direct' OR (responder_id IS NOT NULL AND initiator_id <> responder_id)
    )
);

CREATE INDEX IF NOT EXISTS idx_trades_initiator ON public.trades (initiator_id, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_trades_responder ON public.trades (responder_id, status, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_trades_status ON public.trades (status);

DROP TRIGGER IF EXISTS trg_trades_updated_at ON public.trades;
CREATE TRIGGER trg_trades_updated_at
    BEFORE UPDATE ON public.trades
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

-- Wire up listings.reserved_by_trade_id FK slot created in Phase 1
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_listings_reserved_trade'
    ) THEN
        ALTER TABLE public.listings
            ADD CONSTRAINT fk_listings_reserved_trade
            FOREIGN KEY (reserved_by_trade_id) REFERENCES public.trades(id) ON DELETE SET NULL;
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_listings_reserved_trade
    ON public.listings (reserved_by_trade_id)
    WHERE reserved_by_trade_id IS NOT NULL;

-- ============================================================================
-- 3. TRADE ITEMS (active items currently attached to a trade)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.trade_items (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trade_id        UUID NOT NULL REFERENCES public.trades(id) ON DELETE CASCADE,
    listing_id      UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    from_user_id    UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    to_user_id      UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_trade_items_trade ON public.trade_items (trade_id, is_active);
CREATE INDEX IF NOT EXISTS idx_trade_items_listing ON public.trade_items (listing_id, is_active);

-- ============================================================================
-- 4. TRADE OFFERS (immutable negotiation & counter-offer history)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.trade_offers (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trade_id        UUID NOT NULL REFERENCES public.trades(id) ON DELETE CASCADE,
    proposed_by_id  UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    snapshot        JSONB NOT NULL DEFAULT '{}'::jsonb,
    message         TEXT NOT NULL DEFAULT '' CHECK (char_length(message) <= 1000),
    status          TEXT NOT NULL DEFAULT 'open'
                    CHECK (status IN ('open', 'accepted', 'rejected', 'superseded')),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_trade_offers_trade ON public.trade_offers (trade_id, created_at DESC);

-- ============================================================================
-- 5. NOTIFICATIONS (in-app alerts for matches & trade events)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.notifications (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    type        TEXT NOT NULL CHECK (type IN ('match', 'cycle_invite', 'trade_update', 'message', 'moderation')),
    title       TEXT NOT NULL CHECK (char_length(title) <= 160),
    body        TEXT NOT NULL DEFAULT '' CHECK (char_length(body) <= 600),
    link_url    TEXT NULL,
    metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_read     BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_notifications_user
    ON public.notifications (user_id, is_read, created_at DESC);

-- ============================================================================
-- 6. ROW LEVEL SECURITY (RLS)
-- ============================================================================
ALTER TABLE public.direct_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trades ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trade_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trade_offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY;

CREATE POLICY "Users view matches involving their listings"
    ON public.direct_matches FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.listings l
            WHERE l.owner_id = auth.uid()
              AND (l.id = source_listing_id OR l.id = target_listing_id)
        )
    );

CREATE POLICY "Participants view own trades"
    ON public.trades FOR SELECT
    USING (auth.uid() = initiator_id OR auth.uid() = responder_id);

CREATE POLICY "Participants view trade items"
    ON public.trade_items FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.trades t
            WHERE t.id = trade_id
              AND (t.initiator_id = auth.uid() OR t.responder_id = auth.uid())
        )
    );

CREATE POLICY "Participants view trade offers"
    ON public.trade_offers FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.trades t
            WHERE t.id = trade_id
              AND (t.initiator_id = auth.uid() OR t.responder_id = auth.uid())
        )
    );

CREATE POLICY "Users manage own notifications"
    ON public.notifications FOR ALL
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);
