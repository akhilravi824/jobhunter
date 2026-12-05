import {
  ELIGIBLE_SPONSORSHIP_STATUSES,
  type Employer,
  type Job,
  type JobWithEmployer,
  type Profile,
  type SponsorshipStatus,
} from "../types/contract";

/**
 * DATA_CONTRACT.md verified jobs rule:
 *   status = 'open'
 *   employment_type = 'full_time'
 *   sponsorship_status IN ('offered', 'conditional', 'transfer_only')
 *   verified_at IS NOT NULL
 *
 * Unknown is never treated as eligibility.
 */
export function isVerifiedEligibleJob(job: Job): boolean {
  return (
    job.status === "open" &&
    job.employment_type === "full_time" &&
    ELIGIBLE_SPONSORSHIP_STATUSES.includes(job.sponsorship_status) &&
    job.verified_at !== null &&
    job.verified_at.trim().length > 0
  );
}

/**
 * DATA_CONTRACT.md date sorting rule:
 *   posted_date DESC NULLS LAST
 *   NEVER substitute first_seen_at for posted_date.
 */
export function compareJobsByPostedDateDesc(a: Job, b: Job): number {
  const aDate = a.posted_date?.trim() || null;
  const bDate = b.posted_date?.trim() || null;

  if (aDate === null && bDate === null) {
    return a.title.localeCompare(b.title);
  }
  if (aDate === null) {
    return 1; // NULLS LAST
  }
  if (bDate === null) {
    return -1; // NULLS LAST
  }

  // ISO YYYY-MM-DD strings compare lexicographically in chronological order.
  if (aDate !== bDate) {
    return bDate.localeCompare(aDate);
  }
  return a.title.localeCompare(b.title);
}

export function isSafeHttpsUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export interface JobMatchInfo {
  matchesProfile: boolean;
  matchedRoles: string[];
  matchedLocations: string[];
  matchedSkills: string[];
}

export function evaluateProfileMatch(
  job: JobWithEmployer,
  profile: Profile | null
): JobMatchInfo {
  if (!profile) {
    return {
      matchesProfile: false,
      matchedRoles: [],
      matchedLocations: [],
      matchedSkills: [],
    };
  }

  const titleLower = job.title.toLowerCase();
  const locationLower = job.location.toLowerCase();
  const evidenceLower = (job.sponsorship_evidence || "").toLowerCase();
  const sectorLower = (job.employer?.sector || "").toLowerCase();
  const haystack = `${titleLower} ${sectorLower} ${evidenceLower}`;

  const matchedRoles = profile.target_roles.filter((role) => {
    const norm = role.trim().toLowerCase();
    return norm.length > 0 && titleLower.includes(norm);
  });

  const matchedLocations = profile.preferred_locations.filter((loc) => {
    const norm = loc.trim().toLowerCase();
    return norm.length > 0 && locationLower.includes(norm);
  });

  const matchedSkills = profile.skills.filter((skill) => {
    const norm = skill.trim().toLowerCase();
    return norm.length > 0 && haystack.includes(norm);
  });

  return {
    matchesProfile:
      matchedRoles.length > 0 ||
      matchedLocations.length > 0 ||
      matchedSkills.length > 0,
    matchedRoles,
    matchedLocations,
    matchedSkills,
  };
}

export interface JobFilterCriteria {
  query: string;
  verifiedOnly: boolean;
  sponsorshipStatuses: SponsorshipStatus[];
  employerId: string;
  profileMatchOnly: boolean;
}

export function filterAndSortJobs(
  jobs: JobWithEmployer[],
  criteria: JobFilterCriteria,
  profile: Profile | null
): JobWithEmployer[] {
  const normalizedQuery = criteria.query.trim().toLowerCase();

  return jobs
    .filter((job) => {
      if (criteria.verifiedOnly && !isVerifiedEligibleJob(job)) {
        return false;
      }

      if (
        criteria.sponsorshipStatuses.length > 0 &&
        !criteria.sponsorshipStatuses.includes(job.sponsorship_status)
      ) {
        return false;
      }

      if (criteria.employerId && job.employer_id !== criteria.employerId) {
        return false;
      }

      if (criteria.profileMatchOnly) {
        const match = evaluateProfileMatch(job, profile);
        if (!match.matchesProfile) {
          return false;
        }
      }

      if (normalizedQuery) {
        const searchable = [
          job.title,
          job.location,
          job.requisition_id,
          job.employer?.name ?? "",
          job.employer?.sector ?? "",
          job.sponsorship_evidence ?? "",
        ]
          .join(" ")
          .toLowerCase();

        if (!searchable.includes(normalizedQuery)) {
          return false;
        }
      }

      return true;
    })
    .sort(compareJobsByPostedDateDesc);
}

export function attachEmployers(
  jobs: Job[],
  employers: Employer[]
): JobWithEmployer[] {
  const byId = new Map(employers.map((emp) => [emp.id, emp]));
  return jobs.map((job) => ({
    ...job,
    employer: byId.get(job.employer_id),
  }));
}

export function formatIsoDate(isoDate: string | null): string {
  if (!isoDate) return "Date not listed";
  const parts = isoDate.split("-");
  if (parts.length !== 3) return isoDate;
  const year = Number(parts[0]);
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  if (!year || !month || !day) return isoDate;
  const date = new Date(Date.UTC(year, month - 1, day));
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
}

export function formatTimestamp(isoTimestamp: string | null): string {
  if (!isoTimestamp) return "Not verified";
  const date = new Date(isoTimestamp);
  if (Number.isNaN(date.getTime())) return isoTimestamp;
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}
