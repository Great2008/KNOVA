-- KNOVA school-link transition: keep legacy admission numbers for existing rows,
-- but stop asking students to provide them during the new school-link request flow.
ALTER TABLE public.school_links
    ALTER COLUMN admission_number DROP NOT NULL;

ALTER TABLE public.school_links
    ADD COLUMN IF NOT EXISTS class_id uuid;

CREATE INDEX IF NOT EXISTS school_links_class_id_idx
    ON public.school_links (class_id)
    WHERE class_id IS NOT NULL;

COMMENT ON COLUMN public.school_links.class_id IS
    'SAGE institution_classes UUID selected by the student and verified by SAGE.';
