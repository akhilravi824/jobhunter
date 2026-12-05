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

-- Core effective privilege matrix: expect all 15 grants_match values true.
WITH expected(role_name, table_name, allowed) AS (
 VALUES ('anon','profiles',ARRAY[]::text[]),('anon','saved_jobs',ARRAY[]::text[]),
 ('anon','employers',ARRAY[]::text[]),('anon','jobs',ARRAY[]::text[]),('anon','crawl_runs',ARRAY[]::text[]),
 ('authenticated','profiles',ARRAY['SELECT','INSERT','UPDATE','DELETE']),
 ('authenticated','saved_jobs',ARRAY['SELECT','INSERT','UPDATE','DELETE']),
 ('authenticated','employers',ARRAY['SELECT']),('authenticated','jobs',ARRAY['SELECT']),
 ('authenticated','crawl_runs',ARRAY[]::text[]),
 ('service_role','profiles',ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']),
 ('service_role','saved_jobs',ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']),
 ('service_role','employers',ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']),
 ('service_role','jobs',ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']),
 ('service_role','crawl_runs',ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER'])
)
SELECT role_name, table_name,
 bool_and(has_table_privilege(role_name,'public.'||table_name,privilege)=(privilege=ANY(allowed))) AS grants_match
FROM expected CROSS JOIN unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER']) AS p(privilege)
GROUP BY role_name,table_name ORDER BY role_name,table_name;

-- Browser roles must not execute the automatic-RLS SECURITY DEFINER helper.
SELECT
  NOT has_function_privilege('anon','public.rls_auto_enable()','EXECUTE') AS anon_helper_execution_blocked,
  NOT has_function_privilege('authenticated','public.rls_auto_enable()','EXECUTE') AS authenticated_helper_execution_blocked,
  has_function_privilege('postgres','public.rls_auto_enable()','EXECUTE') AS helper_owner_access_retained,
  has_function_privilege('service_role','public.rls_auto_enable()','EXECUTE') AS helper_service_access_retained,
  (SELECT evtenabled='O' FROM pg_event_trigger WHERE evtname='ensure_rls') AS automatic_rls_trigger_enabled;
