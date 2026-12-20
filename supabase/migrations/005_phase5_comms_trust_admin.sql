-- ============================================================================
-- Swapers — Phase 5 Migration: Chat, Reviews, Blocks, Reports & Admin
-- Run in Supabase Dashboard -> SQL Editor AFTER 004_phase4_ai.sql.
-- ============================================================================

-- Conversations (1:1 direct, trade-specific, or multi-person cycle group chat)
CREATE TABLE IF NOT EXISTS public.conversations (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_type   TEXT NOT NULL CHECK (conversation_type IN ('direct', 'trade', 'cycle')),
    trade_id            UUID NULL UNIQUE REFERENCES public.trades(id) ON DELETE CASCADE,
    cycle_id            UUID NULL UNIQUE REFERENCES public.barter_cycles(id) ON DELETE CASCADE,
    title               TEXT NOT NULL DEFAULT '',
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_conversations_updated_at ON public.conversations;
CREATE TRIGGER trg_conversations_updated_at
    BEFORE UPDATE ON public.conversations
    FOR EACH ROW EXECUTE FUNCTION public.handle_updated_at();

CREATE TABLE IF NOT EXISTS public.conversation_participants (
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    last_read_at    TIMESTAMPTZ NULL,
    PRIMARY KEY (conversation_id, user_id)
);

CREATE TABLE IF NOT EXISTS public.messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    sender_id       UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    body            TEXT NOT NULL CHECK (char_length(trim(body)) BETWEEN 1 AND 2000),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_messages_conv_created
    ON public.messages (conversation_id, created_at DESC);

-- Ratings & Reviews (after completed trades)
CREATE TABLE IF NOT EXISTS public.reviews (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    trade_id    UUID NOT NULL REFERENCES public.trades(id) ON DELETE CASCADE,
    reviewer_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    reviewee_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comment     TEXT NOT NULL DEFAULT '' CHECK (char_length(comment) <= 800),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_review_not_self CHECK (reviewer_id <> reviewee_id),
    CONSTRAINT uq_review_once UNIQUE (trade_id, reviewer_id, reviewee_id)
);

CREATE INDEX IF NOT EXISTS idx_reviews_reviewee ON public.reviews (reviewee_id, created_at DESC);

-- User Blocks
CREATE TABLE IF NOT EXISTS public.user_blocks (
    blocker_id  UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    blocked_id  UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (blocker_id, blocked_id),
    CONSTRAINT chk_block_not_self CHECK (blocker_id <> blocked_id)
);

-- Reports (user or listing moderation)
CREATE TABLE IF NOT EXISTS public.reports (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK (target_type IN ('user', 'listing')),
    target_id   UUID NOT NULL,
    reason      TEXT NOT NULL CHECK (char_length(trim(reason)) BETWEEN 3 AND 120),
    details     TEXT NOT NULL DEFAULT '' CHECK (char_length(details) <= 1000),
    status      TEXT NOT NULL DEFAULT 'open'
                CHECK (status IN ('open', 'reviewing', 'resolved', 'dismissed')),
    resolved_by UUID NULL REFERENCES public.profiles(id) ON DELETE SET NULL,
    admin_note  TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_reports_status ON public.reports (status, created_at DESC);

-- Optional phone verification metadata
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS phone_number TEXT NULL;

-- Security-definer helper enables safe participant checks for RLS and Realtime without recursion
CREATE OR REPLACE FUNCTION public.is_conversation_participant(target_conversation_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.conversation_participants cp
        WHERE cp.conversation_id = target_conversation_id
          AND cp.user_id = auth.uid()
    );
$$;

REVOKE ALL ON FUNCTION public.is_conversation_participant(UUID) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_conversation_participant(UUID) TO authenticated;

-- Row Level Security
ALTER TABLE public.conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversation_participants ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_blocks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Participants view conversations" ON public.conversations;
CREATE POLICY "Participants view conversations"
    ON public.conversations FOR SELECT
    TO authenticated
    USING (public.is_conversation_participant(id));

DROP POLICY IF EXISTS "Participants view conversation members" ON public.conversation_participants;
CREATE POLICY "Participants view conversation members"
    ON public.conversation_participants FOR SELECT
    TO authenticated
    USING (user_id = auth.uid() OR public.is_conversation_participant(conversation_id));

DROP POLICY IF EXISTS "Participants view messages" ON public.messages;
CREATE POLICY "Participants view messages"
    ON public.messages FOR SELECT
    TO authenticated
    USING (public.is_conversation_participant(conversation_id));

DROP POLICY IF EXISTS "Reviews are publicly readable" ON public.reviews;
CREATE POLICY "Reviews are publicly readable"
    ON public.reviews FOR SELECT USING (true);

DROP POLICY IF EXISTS "Users manage own blocks" ON public.user_blocks;
CREATE POLICY "Users manage own blocks"
    ON public.user_blocks FOR ALL
    USING (auth.uid() = blocker_id)
    WITH CHECK (auth.uid() = blocker_id);

DROP POLICY IF EXISTS "Users view own filed reports" ON public.reports;
CREATE POLICY "Users view own filed reports"
    ON public.reports FOR SELECT
    USING (auth.uid() = reporter_id);

-- Enable Supabase Realtime on messages & notifications (independently idempotent)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE public.messages;
    END IF;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE public.notifications;
    END IF;
EXCEPTION WHEN duplicate_object THEN
    NULL;
END $$;
