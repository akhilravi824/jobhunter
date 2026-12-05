import type { PostgrestError, SupabaseClient } from "@supabase/supabase-js";
import {
  DEMO_EMPLOYERS,
  DEMO_JOBS,
  DEMO_PROFILE,
  DEMO_SAVED_JOBS,
} from "../fixtures/demoData";
import type {
  Employer,
  Job,
  Profile,
  ProfileUpsertInput,
  SavedJob,
  SavedJobUpsertInput,
} from "../types/contract";

export class SessionExpiredError extends Error {
  constructor(message = "Your session has expired. Please sign in again.") {
    super(message);
    this.name = "SessionExpiredError";
  }
}

export interface DataService {
  fetchEmployers(): Promise<Employer[]>;
  fetchJobs(): Promise<Job[]>;
  fetchProfile(userId: string): Promise<Profile | null>;
  upsertProfile(input: ProfileUpsertInput): Promise<Profile>;
  fetchSavedJobs(userId: string): Promise<SavedJob[]>;
  upsertSavedJob(input: SavedJobUpsertInput): Promise<SavedJob>;
  deleteSavedJob(userId: string, jobId: string): Promise<void>;
}

function throwIfAuthError(error: PostgrestError): never {
  const msg = error.message.toLowerCase();
  if (
    error.code === "PGRST301" ||
    error.code === "PGRST302" ||
    msg.includes("jwt expired") ||
    msg.includes("invalid jwt") ||
    msg.includes("not authenticated")
  ) {
    throw new SessionExpiredError();
  }
  throw new Error(error.message);
}

/**
 * Live Supabase data service adhering strictly to RLS and DATA_CONTRACT.md:
 * - SELECT only on shared employers and jobs (never writes shared catalog)
 * - Never queries service-only crawl_runs
 * - Scoped CRUD on current user's profiles and saved_jobs
 */
export function createSupabaseDataService(client: SupabaseClient): DataService {
  return {
    async fetchEmployers(): Promise<Employer[]> {
      const { data, error } = await client
        .from("employers")
        .select(
          "id,name,slug,sector,career_url,ats,fortune_rank,fortune_year,coverage_status,last_checked_at,coverage_note"
        )
        .order("fortune_rank", { ascending: true, nullsFirst: false })
        .order("name", { ascending: true });

      if (error) throwIfAuthError(error);
      return (data ?? []) as Employer[];
    },

    async fetchJobs(): Promise<Job[]> {
      const { data, error } = await client
        .from("jobs")
        .select(
          "id,employer_id,requisition_id,title,location,employment_type,apply_url,posted_date,sponsorship_status,sponsorship_evidence,status,verified_at,first_seen_at"
        )
        .order("posted_date", { ascending: false, nullsFirst: false });

      if (error) throwIfAuthError(error);
      return (data ?? []) as Job[];
    },

    async fetchProfile(userId: string): Promise<Profile | null> {
      const { data, error } = await client
        .from("profiles")
        .select(
          "user_id,display_name,target_roles,skills,preferred_locations,visa_required,created_at,updated_at"
        )
        .eq("user_id", userId)
        .maybeSingle();

      if (error) throwIfAuthError(error);
      return (data as Profile | null) ?? null;
    },

    async upsertProfile(input: ProfileUpsertInput): Promise<Profile> {
      const { data, error } = await client
        .from("profiles")
        .upsert(
          {
            user_id: input.user_id,
            display_name: input.display_name.trim(),
            target_roles: input.target_roles,
            skills: input.skills,
            preferred_locations: input.preferred_locations,
            visa_required: input.visa_required,
          },
          { onConflict: "user_id" }
        )
        .select(
          "user_id,display_name,target_roles,skills,preferred_locations,visa_required,created_at,updated_at"
        )
        .single();

      if (error) throwIfAuthError(error);
      return data as Profile;
    },

    async fetchSavedJobs(userId: string): Promise<SavedJob[]> {
      const { data, error } = await client
        .from("saved_jobs")
        .select("user_id,job_id,status,notes,created_at,updated_at")
        .eq("user_id", userId)
        .order("updated_at", { ascending: false });

      if (error) throwIfAuthError(error);
      return (data ?? []) as SavedJob[];
    },

    async upsertSavedJob(input: SavedJobUpsertInput): Promise<SavedJob> {
      const { data, error } = await client
        .from("saved_jobs")
        .upsert(
          {
            user_id: input.user_id,
            job_id: input.job_id,
            status: input.status,
            notes: input.notes,
          },
          { onConflict: "user_id,job_id" }
        )
        .select("user_id,job_id,status,notes,created_at,updated_at")
        .single();

      if (error) throwIfAuthError(error);
      return data as SavedJob;
    },

    async deleteSavedJob(userId: string, jobId: string): Promise<void> {
      const { error } = await client
        .from("saved_jobs")
        .delete()
        .eq("user_id", userId)
        .eq("job_id", jobId);

      if (error) throwIfAuthError(error);
    },
  };
}

/**
 * In-memory fixture store used ONLY when explicit Demo Mode is active.
 */
export function createDemoDataService(): DataService {
  let profile: Profile | null = { ...DEMO_PROFILE };
  let savedJobs: SavedJob[] = DEMO_SAVED_JOBS.map((item) => ({ ...item }));

  return {
    async fetchEmployers(): Promise<Employer[]> {
      return DEMO_EMPLOYERS.map((emp) => ({ ...emp }));
    },

    async fetchJobs(): Promise<Job[]> {
      return DEMO_JOBS.map((job) => ({ ...job }));
    },

    async fetchProfile(userId: string): Promise<Profile | null> {
      if (!profile || profile.user_id !== userId) return null;
      return { ...profile };
    },

    async upsertProfile(input: ProfileUpsertInput): Promise<Profile> {
      const now = new Date().toISOString();
      profile = {
        user_id: input.user_id,
        display_name: input.display_name.trim(),
        target_roles: [...input.target_roles],
        skills: [...input.skills],
        preferred_locations: [...input.preferred_locations],
        visa_required: input.visa_required,
        created_at: profile?.created_at ?? now,
        updated_at: now,
      };
      return { ...profile };
    },

    async fetchSavedJobs(userId: string): Promise<SavedJob[]> {
      return savedJobs
        .filter((item) => item.user_id === userId)
        .map((item) => ({ ...item }));
    },

    async upsertSavedJob(input: SavedJobUpsertInput): Promise<SavedJob> {
      const now = new Date().toISOString();
      const idx = savedJobs.findIndex(
        (item) => item.user_id === input.user_id && item.job_id === input.job_id
      );
      if (idx >= 0) {
        const updated: SavedJob = {
          ...savedJobs[idx],
          status: input.status,
          notes: input.notes,
          updated_at: now,
        };
        savedJobs[idx] = updated;
        return { ...updated };
      }
      const created: SavedJob = {
        user_id: input.user_id,
        job_id: input.job_id,
        status: input.status,
        notes: input.notes,
        created_at: now,
        updated_at: now,
      };
      savedJobs = [created, ...savedJobs];
      return { ...created };
    },

    async deleteSavedJob(userId: string, jobId: string): Promise<void> {
      savedJobs = savedJobs.filter(
        (item) => !(item.user_id === userId && item.job_id === jobId)
      );
    },
  };
}
