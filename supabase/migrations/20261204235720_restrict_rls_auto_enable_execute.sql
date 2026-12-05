BEGIN;
-- This function is invoked by the ensure_rls event trigger, not browser clients.
-- Keep its definition, event trigger, owner and service_role grant unchanged.
REVOKE EXECUTE ON FUNCTION public.rls_auto_enable() FROM PUBLIC, anon, authenticated;
COMMIT;
