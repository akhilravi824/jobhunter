-- Read-only structural checks. Run in Supabase SQL Editor after migration.
SELECT name AS table_name,
       to_regclass('public.' || name) IS NOT NULL AS exists_in_public,
       COALESCE(c.relrowsecurity, false) AS rls_enabled
FROM (VALUES ('profiles'), ('employers'), ('jobs'), ('saved_jobs'), ('crawl_runs')) AS t(name)
LEFT JOIN pg_class c ON c.oid = to_regclass('public.' || name)
ORDER BY name;

SELECT tablename, policyname, roles, cmd, qual, with_check
FROM pg_policies
WHERE schemaname='public' AND tablename IN ('profiles','employers','jobs','saved_jobs','crawl_runs')
ORDER BY tablename, policyname;

-- Check customer-facing privileges. All results should be true.
SELECT
  NOT has_table_privilege('anon','public.jobs','SELECT') AS anonymous_catalog_blocked,
  has_table_privilege('authenticated','public.jobs','SELECT') AS authenticated_catalog_read,
  NOT has_table_privilege('authenticated','public.jobs','INSERT,UPDATE,DELETE') AS catalog_writes_blocked,
  NOT has_table_privilege('authenticated','public.employers','INSERT,UPDATE,DELETE') AS employer_writes_blocked,
  NOT has_table_privilege('authenticated','public.crawl_runs','SELECT,INSERT,UPDATE,DELETE') AS crawl_logs_blocked,
  has_table_privilege('authenticated','public.profiles','SELECT') AS profile_read_granted,
  has_table_privilege('authenticated','public.saved_jobs','SELECT') AS saved_jobs_read_granted,
  has_table_privilege('service_role','public.jobs','INSERT') AS backend_insert_granted;
