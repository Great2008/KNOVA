-- Allow KNOVA to authenticate with the central SAGE Supabase Auth project.
-- Existing KNOVA profile IDs and all academic history remain unchanged.
-- Local auth.users rows are retained for the one-time account-linking process.
ALTER TABLE public.profiles
  DROP CONSTRAINT IF EXISTS profiles_id_fkey;

CREATE TABLE IF NOT EXISTS public.identity_links (
  central_user_id uuid PRIMARY KEY,
  knova_user_id uuid NOT NULL UNIQUE
    REFERENCES public.profiles(id) ON DELETE RESTRICT,
  link_method text NOT NULL DEFAULT 'verified_email'
    CHECK (link_method IN ('verified_email', 'account_migration', 'same_uuid')),
  linked_at timestamptz NOT NULL DEFAULT now(),
  sage_profile_provisioned_at timestamptz
);

CREATE INDEX IF NOT EXISTS identity_links_knova_user_id_idx
  ON public.identity_links (knova_user_id);

ALTER TABLE public.identity_links ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.identity_links FROM anon, authenticated;

COMMENT ON TABLE public.identity_links IS
  'Maps the central SAGE Auth subject to an existing KNOVA profile ID. KNOVA backend only; profile and learning history IDs are preserved.';
COMMENT ON COLUMN public.profiles.id IS
  'KNOVA-local profile identifier. May differ from the central SAGE Auth subject; see identity_links.';
