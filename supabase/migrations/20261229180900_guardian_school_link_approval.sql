-- Guardian approval is required before any under-18 student's school identity is sent to SAGE.
CREATE TABLE IF NOT EXISTS public.school_link_consents (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    student_user_id uuid NOT NULL REFERENCES public.profiles(id) ON DELETE RESTRICT,
    institution_name text NOT NULL,
    class_name text NOT NULL,
    school_code text NOT NULL CHECK (school_code ~ '^[A-HJ-NP-Z2-9]{8}$'),
    class_id uuid NOT NULL,
    terms_version text NOT NULL,
    status text NOT NULL DEFAULT 'pending_guardian'
        CHECK (status IN ('pending_guardian', 'approving', 'approved', 'rejected', 'cancelled')),
    requested_at timestamptz NOT NULL DEFAULT now(),
    decided_at timestamptz,
    decided_by_guardian_id uuid REFERENCES public.profiles(id) ON DELETE RESTRICT,
    CONSTRAINT school_link_consents_decision_consistent CHECK (
        (status IN ('pending_guardian', 'approving') AND decided_at IS NULL AND decided_by_guardian_id IS NULL)
        OR (status IN ('approved', 'rejected', 'cancelled') AND decided_at IS NOT NULL)
    )
);
CREATE UNIQUE INDEX IF NOT EXISTS school_link_consents_one_open_per_student
    ON public.school_link_consents (student_user_id)
    WHERE status IN ('pending_guardian', 'approving');
CREATE INDEX IF NOT EXISTS school_link_consents_guardian_queue
    ON public.school_link_consents (decided_by_guardian_id, status, requested_at DESC);
ALTER TABLE public.school_link_consents ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.school_link_consents FROM anon, authenticated;
COMMENT ON TABLE public.school_link_consents IS
    'Under-18 school-link requests held inside KNOVA until a verified active guardian explicitly approves disclosure to SAGE.';
