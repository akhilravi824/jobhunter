# JobHunter Supabase setup
Target project: https://ugjvomfebvolcrwmoilc.supabase.co

1. Open https://supabase.com/dashboard/project/ugjvomfebvolcrwmoilc/sql/new. Inspect existing public tables first. Do not apply the fresh-project migration over existing tables without review.
2. Run the contents of supabase/migrations/202612030001_foundation.sql in the SQL editor once. It creates the five tables with RLS, least-privilege browser grants and indexes in a transaction. No existing customer data is imported.
3. Run supabase/verify_foundation.sql separately. Expect five tables with RLS enabled, expected policies and grants, and true checks. This is structural verification, not a two-user isolation test.
4. Configure frontend/.env.local: VITE_SUPABASE_URL=https://ugjvomfebvolcrwmoilc.supabase.co and VITE_SUPABASE_PUBLISHABLE_KEY=<new project's publishable key>. Never put server credentials in VITE_ variables. The Gemini branch still needs this configuration change.
5. Configure backend environment: SUPABASE_URL=https://ugjvomfebvolcrwmoilc.supabase.co, SUPABASE_SERVICE_ROLE_KEY=<new project's legacy service_role JWT>. Store only in authorized secret storage; do not paste into chat or commit to Git. Do not reuse credentials from the previous project.
6. Test login, account isolation, and authorized ingestion using staging records before real customer access. No deployment or migration execution has been verified.
