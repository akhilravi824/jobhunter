import { useEffect, useMemo, useState } from "react";
import {
  Bookmark,
  BookmarkCheck,
  Calendar,
  CheckCircle2,
  ExternalLink,
  Filter,
  MapPin,
  Quote,
  Search,
  Sparkles,
} from "lucide-react";
import {
  evaluateProfileMatch,
  filterAndSortJobs,
  formatIsoDate,
  formatTimestamp,
  isSafeHttpsUrl,
  isVerifiedEligibleJob,
} from "../lib/jobFilters";
import {
  ALL_SPONSORSHIP_STATUSES,
  type Employer,
  type JobWithEmployer,
  type Profile,
  type SavedJob,
  type SponsorshipStatus,
} from "../types/contract";
import {
  EmploymentTypeLabel,
  SponsorshipBadge,
  TrackerStatusBadge,
} from "./StatusBadge";

interface JobsViewProps {
  jobs: JobWithEmployer[];
  employers: Employer[];
  profile: Profile | null;
  savedJobsByJobId: Map<string, SavedJob>;
  savingJobId: string | null;
  onSaveJob: (jobId: string) => Promise<void>;
  onOpenTracker: () => void;
}

const SPONSORSHIP_LABELS: Record<SponsorshipStatus, string> = {
  offered: "Offered",
  conditional: "Conditional",
  transfer_only: "Transfer only",
  denied: "Denied",
  unknown: "Unknown",
};

export function JobsView({
  jobs,
  employers,
  profile,
  savedJobsByJobId,
  savingJobId,
  onSaveJob,
  onOpenTracker,
}: JobsViewProps) {
  const [query, setQuery] = useState("");
  const totalVerifiedCount = useMemo(
    () => jobs.filter(isVerifiedEligibleJob).length,
    [jobs]
  );
  const [verifiedOnly, setVerifiedOnly] = useState<boolean>(
    () => (profile ? profile.visa_required : true) && totalVerifiedCount > 0
  );
  const [userToggledVerified, setUserToggledVerified] = useState(false);

  useEffect(() => {
    if (!userToggledVerified) {
      setVerifiedOnly(
        (profile ? profile.visa_required : true) && totalVerifiedCount > 0
      );
    }
  }, [profile, totalVerifiedCount, userToggledVerified]);

  const [selectedStatuses, setSelectedStatuses] = useState<SponsorshipStatus[]>(
    []
  );
  const [employerId, setEmployerId] = useState("");
  const [profileMatchOnly, setProfileMatchOnly] = useState(false);

  const toggleStatus = (status: SponsorshipStatus) => {
    setSelectedStatuses((prev) =>
      prev.includes(status)
        ? prev.filter((item) => item !== status)
        : [...prev, status]
    );
  };

  const filteredJobs = useMemo(
    () =>
      filterAndSortJobs(
        jobs,
        {
          query,
          verifiedOnly,
          sponsorshipStatuses: selectedStatuses,
          employerId,
          profileMatchOnly,
        },
        profile
      ),
    [jobs, query, verifiedOnly, selectedStatuses, employerId, profileMatchOnly, profile]
  );

  return (
    <section className="space-y-5">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Job Discovery</h1>
          <p className="mt-1 text-sm text-slate-600">
            Sorted by <span className="font-medium">posted date (newest first, undated last)</span>.
            Verified eligible jobs require open status, full-time confirmation,
            explicit sponsorship evidence, and a source verification timestamp.
          </p>
        </div>
        <div className="text-xs text-slate-500">
          Showing <strong className="text-slate-900">{filteredJobs.length}</strong>{" "}
          of {jobs.length} catalog roles ({totalVerifiedCount} verified eligible)
        </div>
      </div>

      {/* Filters Panel */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-5">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="search"
              aria-label="Search jobs"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search title, employer, location, requisition ID..."
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div className="md:col-span-4">
            <select
              aria-label="Filter by employer"
              value={employerId}
              onChange={(e) => setEmployerId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
            >
              <option value="">All employers ({employers.length})</option>
              {employers.map((emp) => (
                <option key={emp.id} value={emp.id}>
                  {emp.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-3 md:col-span-3 md:justify-end">
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-800">
              <input
                type="checkbox"
                checked={verifiedOnly}
                onChange={(e) => {
                  setUserToggledVerified(true);
                  setVerifiedOnly(e.target.checked);
                }}
                className="h-4 w-4 rounded border-slate-300 text-slate-900"
              />
              Verified eligible only
            </label>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 inline-flex items-center gap-1 text-xs font-medium text-slate-500">
              <Filter className="h-3.5 w-3.5" />
              Sponsorship:
            </span>
            {ALL_SPONSORSHIP_STATUSES.map((status) => {
              const active = selectedStatuses.includes(status);
              return (
                <button
                  key={status}
                  type="button"
                  onClick={() => toggleStatus(status)}
                  className={`rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                    active
                      ? "border-slate-900 bg-slate-900 text-white"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {SPONSORSHIP_LABELS[status]}
                </button>
              );
            })}
            {selectedStatuses.length > 0 && (
              <button
                type="button"
                onClick={() => setSelectedStatuses([])}
                className="ml-1 text-xs font-medium text-slate-500 underline hover:text-slate-900"
              >
                Clear
              </button>
            )}
          </div>

          {profile && (
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={profileMatchOnly}
                onChange={(e) => setProfileMatchOnly(e.target.checked)}
                className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900"
              />
              <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
              Match my profile preferences
            </label>
          )}
        </div>
      </div>

      {/* Results List */}
      {filteredJobs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-sm font-medium text-slate-900">
            No jobs match your current filters
          </p>
          <p className="mt-1 text-xs text-slate-600">
            {jobs.length === 0
              ? "The shared catalog has no ingested jobs yet. Check Employer Coverage for crawl status."
              : verifiedOnly
                ? "Unknown sponsorship or unverified roles are excluded while 'Verified eligible only' is enabled."
                : "Try broadening your search terms or clearing filters."}
          </p>
          {(query || employerId || selectedStatuses.length > 0 || profileMatchOnly) && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setEmployerId("");
                setSelectedStatuses([]);
                setProfileMatchOnly(false);
              }}
              className="mt-4 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Reset Filters
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {filteredJobs.map((job) => {
            const verified = isVerifiedEligibleJob(job);
            const saved = savedJobsByJobId.get(job.id);
            const match = evaluateProfileMatch(job, profile);
            const safeUrl = isSafeHttpsUrl(job.apply_url);

            return (
              <article
                key={job.id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-300"
              >
                <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
                  <div className="min-w-0 flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <SponsorshipBadge status={job.sponsorship_status} />
                      <EmploymentTypeLabel type={job.employment_type} />
                      {verified && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                          <CheckCircle2 className="h-3 w-3" />
                          Verified Eligible
                        </span>
                      )}
                      {match.matchesProfile && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                          <Sparkles className="h-3 w-3" />
                          Profile Match
                        </span>
                      )}
                    </div>

                    <div>
                      <h2 className="text-base font-semibold text-slate-900">
                        {safeUrl ? (
                          <a
                            href={job.apply_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 hover:text-indigo-700 hover:underline"
                          >
                            <span>{job.title}</span>
                            <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                          </a>
                        ) : (
                          job.title
                        )}
                      </h2>
                      <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                        <span className="font-medium text-slate-800">
                          {job.employer?.name ?? "Unknown Employer"}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <MapPin className="h-3.5 w-3.5 text-slate-400" />
                          {job.location}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3.5 w-3.5 text-slate-400" />
                          Posted: {formatIsoDate(job.posted_date)}
                        </span>
                        <span className="font-mono text-slate-500">
                          Req: {job.requisition_id}
                        </span>
                      </div>
                    </div>

                    {job.sponsorship_evidence ? (
                      <blockquote className="flex items-start gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
                        <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                        <span>
                          <span className="font-medium text-slate-900">
                            Exact ad excerpt:
                          </span>{" "}
                          “{job.sponsorship_evidence}”
                        </span>
                      </blockquote>
                    ) : (
                      <p className="text-xs italic text-slate-500">
                        No role-specific sponsorship statement extracted. Unknown is
                        not treated as sponsorship eligibility.
                      </p>
                    )}

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-500">
                      <span>Verified: {formatTimestamp(job.verified_at)}</span>
                      <span>Catalog status: {job.status}</span>
                      {match.matchedRoles.length > 0 && (
                        <span>
                          Matched role: {match.matchedRoles.join(", ")}
                        </span>
                      )}
                      {match.matchedLocations.length > 0 && (
                        <span>
                          Matched location: {match.matchedLocations.join(", ")}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex shrink-0 flex-row items-center gap-2 sm:flex-col sm:items-end">
                    {safeUrl ? (
                      <a
                        href={job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
                      >
                        Apply on Employer Site
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    ) : (
                      <span className="rounded-lg border border-slate-200 bg-slate-100 px-3 py-2 text-xs text-slate-500">
                        Invalid apply URL
                      </span>
                    )}

                    {saved ? (
                      <button
                        type="button"
                        onClick={onOpenTracker}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <BookmarkCheck className="h-3.5 w-3.5 text-emerald-600" />
                        <span>In Tracker:</span>
                        <TrackerStatusBadge status={saved.status} />
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={savingJobId === job.id}
                        onClick={() => void onSaveJob(job.id)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        <Bookmark className="h-3.5 w-3.5" />
                        {savingJobId === job.id ? "Saving..." : "Save to Tracker"}
                      </button>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
