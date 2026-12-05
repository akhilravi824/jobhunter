/**
 * Shared client types strictly aligned with docs/DATA_CONTRACT.md and
 * supabase/migrations/202612030001_foundation.sql.
 *
 * Note: crawl_runs is service-only and intentionally omitted from client types.
 */

export type EmploymentType =
  | "full_time"
  | "part_time"
  | "contract"
  | "temporary"
  | "internship"
  | "unknown";

export type SponsorshipStatus =
  | "offered"
  | "conditional"
  | "transfer_only"
  | "denied"
  | "unknown";

export type JobStatus = "open" | "closed" | "unknown";

export type CoverageStatus =
  | "not_checked"
  | "partial"
  | "blocked"
  | "reviewed";

export type SavedJobStatus =
  | "saved"
  | "applied"
  | "interviewing"
  | "rejected"
  | "offered"
  | "withdrawn";

export interface Profile {
  user_id: string;
  display_name: string;
  target_roles: string[];
  skills: string[];
  preferred_locations: string[];
  visa_required: boolean;
  created_at: string;
  updated_at: string;
}

export interface ProfileUpsertInput {
  user_id: string;
  display_name: string;
  target_roles: string[];
  skills: string[];
  preferred_locations: string[];
  visa_required: boolean;
}

export interface Employer {
  id: string;
  name: string;
  slug: string;
  sector: string | null;
  career_url: string | null;
  ats: string | null;
  fortune_rank: number | null;
  fortune_year: number | null;
  coverage_status: CoverageStatus;
  last_checked_at: string | null;
  coverage_note: string | null;
}

export interface Job {
  id: string;
  employer_id: string;
  requisition_id: string;
  title: string;
  location: string;
  employment_type: EmploymentType;
  apply_url: string;
  posted_date: string | null;
  sponsorship_status: SponsorshipStatus;
  sponsorship_evidence: string | null;
  status: JobStatus;
  verified_at: string | null;
  first_seen_at: string;
}

export interface JobWithEmployer extends Job {
  employer?: Employer;
}

export interface SavedJob {
  user_id: string;
  job_id: string;
  status: SavedJobStatus;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface SavedJobUpsertInput {
  user_id: string;
  job_id: string;
  status: SavedJobStatus;
  notes: string;
}

export const ELIGIBLE_SPONSORSHIP_STATUSES: ReadonlyArray<SponsorshipStatus> = [
  "offered",
  "conditional",
  "transfer_only",
];

export const ALL_SPONSORSHIP_STATUSES: ReadonlyArray<SponsorshipStatus> = [
  "offered",
  "conditional",
  "transfer_only",
  "denied",
  "unknown",
];

export const SAVED_JOB_STATUSES: ReadonlyArray<SavedJobStatus> = [
  "saved",
  "applied",
  "interviewing",
  "rejected",
  "offered",
  "withdrawn",
];

export const COVERAGE_STATUSES: ReadonlyArray<CoverageStatus> = [
  "reviewed",
  "partial",
  "blocked",
  "not_checked",
];
