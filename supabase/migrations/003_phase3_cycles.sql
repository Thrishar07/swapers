-- ============================================================================
-- Swapers — Phase 3 Migration: Multi-Person Barter Cycles (NetworkX Engine)
-- Run in Supabase Dashboard -> SQL Editor AFTER 002_phase2_matching_trades.sql.
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.barter_cycles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    canonical_hash          TEXT UNIQUE NOT NULL,
    cycle_length            INTEGER NOT NULL CHECK (cycle_length BETWEEN 3 AND 5),
    overall_score           REAL NOT NULL CHECK (overall_score BETWEEN 0 AND 1),
    min_edge_score          REAL NOT NULL CHECK (min_edge_score BETWEEN 0 AND 1),
    avg_edge_score          REAL NOT NULL CHECK (avg_edge_score BETWEEN 0 AND 1),
    value_fairness_score    REAL NOT NULL CHECK (value_fairness_score BETWEEN 0 AND 1),
    geo_score               REAL NOT NULL CHECK (geo_score BETWEEN 0 AND 1),
    max_distance_km         REAL NULL,
    status                  TEXT NOT NULL DEFAULT 'suggested'
                            CHECK (status IN ('suggested', 'pending_approvals', 'confirmed', 'completed', 'cancelled', 'expired')),
    explanation             JSONB NOT NULL DEFAULT '{}'::jsonb,
    expires_at              TIMESTAMPTZ NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_barter_cycles_status_score
    ON public.barter_cycles (status, overall_score DESC);

DROP TRIGGER IF EXISTS trg_barter_cycles_updated_at ON public.barter_cycles;
CREATE TRIGGER trg_barter_cycles_updated_at
    BEFORE UPDATE ON public.barter_cycles
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TABLE IF NOT EXISTS public.barter_cycle_participants (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cycle_id            UUID NOT NULL REFERENCES public.barter_cycles(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    offered_listing_id  UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    receives_listing_id UUID NOT NULL REFERENCES public.listings(id) ON DELETE CASCADE,
    hop_order           INTEGER NOT NULL CHECK (hop_order >= 0),
    edge_score          REAL NOT NULL CHECK (edge_score BETWEEN 0 AND 1),
    edge_reason         TEXT NOT NULL DEFAULT '',
    decision            TEXT NOT NULL DEFAULT 'pending'
                        CHECK (decision IN ('pending', 'accepted', 'rejected')),
    handoff_confirmed   BOOLEAN NOT NULL DEFAULT FALSE,
    responded_at        TIMESTAMPTZ NULL,
    CONSTRAINT uq_cycle_user UNIQUE (cycle_id, user_id),
    CONSTRAINT uq_cycle_hop UNIQUE (cycle_id, hop_order),
    CONSTRAINT uq_cycle_offered UNIQUE (cycle_id, offered_listing_id)
);

CREATE INDEX IF NOT EXISTS idx_bcp_user ON public.barter_cycle_participants (user_id, decision);
CREATE INDEX IF NOT EXISTS idx_bcp_listing ON public.barter_cycle_participants (offered_listing_id);

-- Wire up trades.cycle_id foreign key reserved in Phase 2
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_trades_cycle_id'
    ) THEN
        ALTER TABLE public.trades
            ADD CONSTRAINT fk_trades_cycle_id
            FOREIGN KEY (cycle_id) REFERENCES public.barter_cycles(id) ON DELETE SET NULL;
    END IF;
END $$;

-- Security-definer helper prevents infinite RLS recursion when checking cycle membership
CREATE OR REPLACE FUNCTION public.is_cycle_participant(target_cycle_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.barter_cycle_participants p
        WHERE p.cycle_id = target_cycle_id
          AND p.user_id = auth.uid()
    );
$$;

REVOKE ALL ON FUNCTION public.is_cycle_participant(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_cycle_participant(UUID) TO authenticated;

-- Row Level Security
ALTER TABLE public.barter_cycles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.barter_cycle_participants ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Participants view own cycles" ON public.barter_cycles;
CREATE POLICY "Participants view own cycles"
    ON public.barter_cycles FOR SELECT
    TO authenticated
    USING (public.is_cycle_participant(id));

DROP POLICY IF EXISTS "Participants view cycle roster" ON public.barter_cycle_participants;
CREATE POLICY "Participants view cycle roster"
    ON public.barter_cycle_participants FOR SELECT
    TO authenticated
    USING (public.is_cycle_participant(cycle_id));
