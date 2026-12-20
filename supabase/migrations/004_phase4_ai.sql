-- ============================================================================
-- Swapers — Phase 4 Migration: AI Embeddings & Valuation Assistance
-- Note: Enable pgvector extension in Supabase -> Database -> Extensions first
-- if you want HNSW vector similarity indexing.
-- ============================================================================

ALTER TABLE public.listings
    ADD COLUMN IF NOT EXISTS ai_valuation JSONB NULL,
    ADD COLUMN IF NOT EXISTS embedding_json JSONB NULL;

ALTER TABLE public.wanted_preferences
    ADD COLUMN IF NOT EXISTS embedding_json JSONB NULL;

-- Optional pgvector upgrade (run only after enabling vector extension in Supabase):
-- CREATE EXTENSION IF NOT EXISTS vector;
-- ALTER TABLE public.listings ADD COLUMN IF NOT EXISTS embedding vector(768);
-- ALTER TABLE public.wanted_preferences ADD COLUMN IF NOT EXISTS embedding vector(768);
-- CREATE INDEX IF NOT EXISTS idx_listings_embedding_hnsw
--     ON public.listings USING hnsw (embedding vector_cosine_ops);
