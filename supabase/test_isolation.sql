-- Run the WHOLE file in one SQL Editor execution as postgres.
-- Uses random fixture IDs, switches to real API roles, and rolls everything back.
-- No signup API calls, emails, real customer changes, or persistent test records.
BEGIN;
SELECT set_config('jobhunter.test_a', gen_random_uuid()::text, true),
       set_config('jobhunter.test_b', gen_random_uuid()::text, true),
       set_config('jobhunter.test_employer', gen_random_uuid()::text, true),
       set_config('jobhunter.test_job', gen_random_uuid()::text, true);
INSERT INTO auth.users(id)
VALUES (current_setting('jobhunter.test_a')::uuid),
       (current_setting('jobhunter.test_b')::uuid);
INSERT INTO public.profiles(user_id, display_name)
VALUES (current_setting('jobhunter.test_a')::uuid, 'isolation fixture A'),
       (current_setting('jobhunter.test_b')::uuid, 'isolation fixture B');

SET LOCAL ROLE service_role;
INSERT INTO public.employers(id, name, slug)
VALUES (current_setting('jobhunter.test_employer')::uuid, 'isolation fixture',
        'isolation-' || current_setting('jobhunter.test_employer'));
INSERT INTO public.jobs(id, employer_id, requisition_id, title, location, apply_url)
VALUES (current_setting('jobhunter.test_job')::uuid,
        current_setting('jobhunter.test_employer')::uuid,
        'isolation-fixture', 'isolation fixture', 'US',
        'https://example.invalid/' || current_setting('jobhunter.test_job'));
INSERT INTO public.saved_jobs(user_id, job_id)
VALUES (current_setting('jobhunter.test_a')::uuid, current_setting('jobhunter.test_job')::uuid),
       (current_setting('jobhunter.test_b')::uuid, current_setting('jobhunter.test_job')::uuid);
RESET ROLE;

DO $test$
DECLARE
    owner_id uuid;
    other_id uuid;
    table_name text;
    visible integer;
    changed integer;
    blocked boolean;
BEGIN
    FOREACH owner_id IN ARRAY ARRAY[
        current_setting('jobhunter.test_a')::uuid,
        current_setting('jobhunter.test_b')::uuid
    ] LOOP
        other_id := CASE WHEN owner_id = current_setting('jobhunter.test_a')::uuid
                         THEN current_setting('jobhunter.test_b')::uuid
                         ELSE current_setting('jobhunter.test_a')::uuid END;
        PERFORM set_config('request.jwt.claim.sub', owner_id::text, true);
        PERFORM set_config('request.jwt.claims',
            json_build_object('sub', owner_id, 'role', 'authenticated')::text, true);
        SET LOCAL ROLE authenticated;
        IF auth.uid() IS DISTINCT FROM owner_id THEN
            RAISE EXCEPTION 'test identity was not set';
        END IF;

        FOREACH table_name IN ARRAY ARRAY['profiles', 'saved_jobs'] LOOP
            EXECUTE format('SELECT count(*) FROM public.%I WHERE user_id IN ($1,$2)', table_name)
                INTO visible USING owner_id, other_id;
            IF visible <> 1 THEN
                RAISE EXCEPTION '%: expected exactly own fixture row', table_name;
            END IF;
            EXECUTE format('UPDATE public.%I SET user_id=user_id WHERE user_id=$1', table_name)
                USING other_id;
            GET DIAGNOSTICS changed = ROW_COUNT;
            IF changed <> 0 THEN RAISE EXCEPTION '%: cross-user update allowed', table_name; END IF;
            EXECUTE format('DELETE FROM public.%I WHERE user_id=$1', table_name) USING other_id;
            GET DIAGNOSTICS changed = ROW_COUNT;
            IF changed <> 0 THEN RAISE EXCEPTION '%: cross-user delete allowed', table_name; END IF;

            blocked := false;
            BEGIN
                EXECUTE format('UPDATE public.%I SET user_id=$1 WHERE user_id=$2', table_name)
                    USING other_id, owner_id;
            EXCEPTION WHEN insufficient_privilege THEN blocked := true;
            END;
            IF NOT blocked THEN RAISE EXCEPTION '%: owner reassignment allowed', table_name; END IF;

            EXECUTE format('DELETE FROM public.%I WHERE user_id=$1', table_name) USING owner_id;
            GET DIAGNOSTICS changed = ROW_COUNT;
            IF changed <> 1 THEN RAISE EXCEPTION '%: own delete failed', table_name; END IF;
            -- An insert for the other identity must fail on RLS before
            -- reaching that user's existing primary key.
            blocked := false;
            BEGIN
                IF table_name = 'profiles' THEN
                    INSERT INTO public.profiles(user_id) VALUES (other_id);
                ELSE
                    INSERT INTO public.saved_jobs(user_id, job_id)
                    VALUES (other_id, current_setting('jobhunter.test_job')::uuid);
                END IF;
            EXCEPTION WHEN insufficient_privilege THEN blocked := true;
            END;
            IF NOT blocked THEN RAISE EXCEPTION '%: cross-user insert allowed', table_name; END IF;
            IF table_name = 'profiles' THEN
                INSERT INTO public.profiles(user_id) VALUES (owner_id);
                UPDATE public.profiles SET display_name='own update verified' WHERE user_id=owner_id;
            ELSE
                INSERT INTO public.saved_jobs(user_id, job_id)
                VALUES (owner_id, current_setting('jobhunter.test_job')::uuid);
                UPDATE public.saved_jobs SET notes='own update verified' WHERE user_id=owner_id;
            END IF;
            GET DIAGNOSTICS changed = ROW_COUNT;
            IF changed <> 1 THEN RAISE EXCEPTION '%: own update failed', table_name; END IF;
        END LOOP;

        SELECT count(*) INTO visible FROM public.jobs
        WHERE id=current_setting('jobhunter.test_job')::uuid;
        IF visible <> 1 THEN RAISE EXCEPTION 'authenticated catalog read failed'; END IF;
        blocked := false;
        BEGIN
            UPDATE public.jobs SET title='should fail'
            WHERE id=current_setting('jobhunter.test_job')::uuid;
        EXCEPTION WHEN insufficient_privilege THEN blocked := true;
        END;
        IF NOT blocked THEN RAISE EXCEPTION 'authenticated catalog write allowed'; END IF;
        blocked := false;
        BEGIN
            PERFORM 1 FROM public.crawl_runs;
        EXCEPTION WHEN insufficient_privilege THEN blocked := true;
        END;
        IF NOT blocked THEN RAISE EXCEPTION 'authenticated crawl log read allowed'; END IF;
        RESET ROLE;
    END LOOP;

    SET LOCAL ROLE anon;
    FOREACH table_name IN ARRAY ARRAY['profiles','saved_jobs','employers','jobs','crawl_runs'] LOOP
        blocked := false;
        BEGIN
            EXECUTE format('SELECT 1 FROM public.%I LIMIT 1', table_name);
        EXCEPTION WHEN insufficient_privilege THEN blocked := true;
        END;
        IF NOT blocked THEN RAISE EXCEPTION '%: anonymous read allowed', table_name; END IF;
    END LOOP;
    RESET ROLE;
END;
$test$;
ROLLBACK;
SELECT true AS isolation_checks_passed_and_fixtures_rolled_back;
