-- Guardian relationships are stored separately from student profiles and school records.
-- Parents can have multiple children; each child can have multiple independently approved guardians.
ALTER TYPE public.user_role ADD VALUE IF NOT EXISTS 'guardian';

CREATE TABLE IF NOT EXISTS public.guardian_links (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    guardian_user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    student_user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    consent_id bigint NOT NULL UNIQUE REFERENCES public.consents(id) ON DELETE RESTRICT,
    relationship text,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'revoked')),
    approved_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT guardian_links_not_self CHECK (guardian_user_id <> student_user_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS guardian_links_active_pair_idx
    ON public.guardian_links (guardian_user_id, student_user_id)
    WHERE status = 'active';

CREATE INDEX IF NOT EXISTS guardian_links_student_idx
    ON public.guardian_links (student_user_id, status);

ALTER TABLE public.guardian_links ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.guardian_links FROM anon, authenticated;

COMMENT ON TABLE public.guardian_links IS
    'Verified parent/guardian relationships. Access is mediated by the KNOVA API; no direct client table access.';
COMMENT ON COLUMN public.guardian_links.consent_id IS
    'The specific guardian consent request approved by this verified guardian account.';
