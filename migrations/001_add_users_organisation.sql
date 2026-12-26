-- Migration: 001_add_users_organisation.sql
-- Purpose:
--   1. Add the `organisation` UUID column to `public.users` referencing `public.organizations(id)`.
--   2. Safely backfill existing users with the ID of the first organisation named 'Nisum'
--      (queried dynamically, never hardcoded).
--   3. Apply NOT NULL only after confirming zero NULL values remain.
--   4. Add foreign key constraint (ON DELETE RESTRICT) and supporting index.
--
-- Safety:
--   - Completely additive and idempotent.
--   - Does NOT drop tables, delete records, truncate tables, or overwrite existing user data.
--   - Raises an error and aborts if the 'Nisum' organisation does not exist (never creates duplicates).

BEGIN;

DO $$
DECLARE
    nisum_id uuid;
    null_count bigint;
BEGIN
    -- Locate the first organisation named 'Nisum' (case-insensitive)
    SELECT id INTO nisum_id
    FROM public.organizations
    WHERE lower(btrim(name)) = 'nisum'
    ORDER BY created_at ASC, id ASC
    LIMIT 1;

    IF nisum_id IS NULL THEN
        RAISE EXCEPTION 'Default organisation "Nisum" not found in public.organizations. Migration aborted.';
    END IF;

    -- 1. Add column as nullable first so existing rows are preserved safely
    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'users'
          AND column_name = 'organisation'
    ) THEN
        ALTER TABLE public.users
            ADD COLUMN organisation uuid;
    END IF;

    -- 2. Backfill any existing rows where organisation is NULL
    UPDATE public.users
    SET organisation = nisum_id
    WHERE organisation IS NULL;

    -- 3. Verify no NULL rows remain before enforcing NOT NULL
    SELECT COUNT(*) INTO null_count
    FROM public.users
    WHERE organisation IS NULL;

    IF null_count > 0 THEN
        RAISE EXCEPTION 'Cannot set users.organisation NOT NULL: % rows still have NULL organisation.', null_count;
    END IF;

    ALTER TABLE public.users
        ALTER COLUMN organisation SET NOT NULL;

    -- 4. Add FK constraint to public.organizations(id) if not already present
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
        WHERE nsp.nspname = 'public'
          AND rel.relname = 'users'
          AND con.conname = 'users_organisation_fkey'
    ) THEN
        ALTER TABLE public.users
            ADD CONSTRAINT users_organisation_fkey
            FOREIGN KEY (organisation)
            REFERENCES public.organizations(id)
            ON DELETE RESTRICT;
    END IF;
END
$$;

-- 5. Index FK column for fast organisation-scoped queries and joins
CREATE INDEX IF NOT EXISTS users_organisation_idx
    ON public.users (organisation);

COMMIT;
