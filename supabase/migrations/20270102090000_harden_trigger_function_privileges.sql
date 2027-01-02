-- Harden trigger-only functions against direct API execution and search_path hijacking.
-- These functions remain callable by their existing database triggers.

ALTER FUNCTION public.handle_new_user() SET search_path = pg_catalog;
ALTER FUNCTION public.block_changes() SET search_path = pg_catalog;
ALTER FUNCTION public.check_subject_choice() SET search_path = public, pg_catalog;

REVOKE EXECUTE ON FUNCTION public.handle_new_user() FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.block_changes() FROM PUBLIC, anon, authenticated;
REVOKE EXECUTE ON FUNCTION public.check_subject_choice() FROM PUBLIC, anon, authenticated;
