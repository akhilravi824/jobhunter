begin;
create table public.profiles (
 user_id uuid primary key references auth.users(id) on delete cascade,
 display_name text not null default '', target_roles text[] not null default '{}',
 skills text[] not null default '{}', preferred_locations text[] not null default '{}',
 visa_required boolean not null default true, created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create table public.employers (
 id uuid primary key default gen_random_uuid(), name text not null, slug text unique not null,
 sector text, career_url text, ats text, fortune_rank integer check (fortune_rank between 1 and 1000),
 fortune_year integer, coverage_status text not null default 'not_checked'
 check (coverage_status in ('not_checked','partial','blocked','reviewed')),
 last_checked_at timestamptz, coverage_note text
);
create table public.jobs (
 id uuid primary key default gen_random_uuid(), employer_id uuid not null references public.employers(id),
 requisition_id text not null, title text not null, location text not null,
 employment_type text not null default 'unknown' check (employment_type in ('full_time','part_time','contract','temporary','internship','unknown')),
 apply_url text not null unique check (apply_url ~ '^https://'), posted_date date,
 sponsorship_status text not null default 'unknown' check (sponsorship_status in ('offered','conditional','transfer_only','denied','unknown')),
 sponsorship_evidence text, status text not null default 'unknown' check (status in ('open','closed','unknown')),
 verified_at timestamptz, first_seen_at timestamptz not null default now(),
 unique(employer_id,requisition_id),
 check (sponsorship_status = 'unknown' or length(trim(coalesce(sponsorship_evidence,''))) > 0)
);
create index jobs_discovery_idx on public.jobs(status,sponsorship_status,posted_date desc nulls last);
create table public.saved_jobs (
 user_id uuid not null references auth.users(id) on delete cascade,
 job_id uuid not null references public.jobs(id) on delete cascade,
 status text not null default 'saved' check (status in ('saved','applied','interviewing','rejected','offered','withdrawn')),
 notes text not null default '', created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 primary key(user_id,job_id)
);
create table public.crawl_runs (
 id uuid primary key default gen_random_uuid(), employer_id uuid references public.employers(id),
 started_at timestamptz not null default now(), finished_at timestamptz,
 outcome text not null default 'running' check(outcome in ('running','partial','blocked','success','error')),
 ads_checked integer not null default 0 check(ads_checked>=0), eligible_count integer not null default 0 check(eligible_count>=0),
 detail text
);
alter table public.profiles enable row level security;
alter table public.employers enable row level security;
alter table public.jobs enable row level security;
alter table public.saved_jobs enable row level security;
alter table public.crawl_runs enable row level security;
revoke all on public.profiles,public.employers,public.jobs,public.saved_jobs,public.crawl_runs from anon,authenticated;
grant select,insert,update,delete on public.profiles,public.saved_jobs to authenticated;
grant select on public.employers,public.jobs to authenticated;
grant all on public.profiles,public.employers,public.jobs,public.saved_jobs,public.crawl_runs to service_role;
create policy own_profile on public.profiles for all to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
create policy own_saved_jobs on public.saved_jobs for all to authenticated using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
create policy employer_read on public.employers for select to authenticated using (true);
create policy job_read on public.jobs for select to authenticated using (true);
create function public.jobhunter_touch_updated_at() returns trigger language plpgsql set search_path='' as $$
begin new.updated_at=now(); return new; end;
$$;
create trigger profiles_touch before update on public.profiles for each row execute function public.jobhunter_touch_updated_at();
create trigger saved_jobs_touch before update on public.saved_jobs for each row execute function public.jobhunter_touch_updated_at();
commit;
