-- Harden trigger-only functions against direct API execution and search_path hijacking.
-- These functions remain callable by their existing database triggers.

-- handle_new_user already uses fully-qualified public.profiles; pin its path.
ALTER FUNCTION public.handle_new_user() SET search_path = pg_catalog;
ALTER FUNCTION public.block_changes() SET search_path = pg_catalog;

-- Qualify every relation before pinning this function to pg_catalog only.
CREATE OR REPLACE FUNCTION public.check_subject_choice()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $function$
DECLARE
  uid uuid;
  total integer;
  missed integer;
BEGIN
  IF TG_OP = 'DELETE' THEN
    uid := OLD.user_id;
  ELSE
    uid := NEW.user_id;
  END IF;

  SELECT count(*) INTO total
  FROM public.user_subjects
  WHERE user_id = uid;

  IF total = 0 THEN
    RETURN NULL;
  END IF;

  SELECT count(*) INTO missed
  FROM public.subjects s
  WHERE s.is_compulsory
    AND NOT EXISTS (
      SELECT 1
      FROM public.user_subjects us
      WHERE us.user_id = uid
        AND us.subject_id = s.id
    );

  IF total <> 4 OR missed > 0 THEN
    RAISE EXCEPTION 'Choose exactly four subjects, including Use of English';
  END IF;

  RETURN NULL;
END
$function$;

REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.block_changes() FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.check_subject_choice() FROM PUBLIC, anon, authenticated;
