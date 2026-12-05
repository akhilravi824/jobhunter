import { useMemo, useState } from "react";
import {
  ClipboardList,
  ExternalLink,
  Save,
  Trash2,
} from "lucide-react";
import { formatTimestamp, isSafeHttpsUrl } from "../lib/jobFilters";
import {
  SAVED_JOB_STATUSES,
  type JobWithEmployer,
  type SavedJob,
  type SavedJobStatus,
} from "../types/contract";
import { SponsorshipBadge, TrackerStatusBadge } from "./StatusBadge";

interface TrackerViewProps {
  savedJobs: SavedJob[];
  jobsById: Map<string, JobWithEmployer>;
  onUpdateSavedJob: (
    jobId: string,
    status: SavedJobStatus,
    notes: string
  ) => Promise<void>;
  onDeleteSavedJob: (jobId: string) => Promise<void>;
  onBrowseJobs: () => void;
}

const STATUS_LABELS: Record<SavedJobStatus, string> = {
  saved: "Saved",
  applied: "Applied",
  interviewing: "Interviewing",
  offered: "Offer Received",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

export function TrackerView({
  savedJobs,
  jobsById,
  onUpdateSavedJob,
  onDeleteSavedJob,
  onBrowseJobs,
}: TrackerViewProps) {
  const [statusFilter, setStatusFilter] = useState<SavedJobStatus | "all">("all");
  const [draftNotes, setDraftNotes] = useState<Record<string, string>>({});
  const [busyJobId, setBusyJobId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const filtered = useMemo(() => {
    if (statusFilter === "all") return savedJobs;
    return savedJobs.filter((item) => item.status === statusFilter);
  }, [savedJobs, statusFilter]);

  const handleStatusChange = async (
    saved: SavedJob,
    nextStatus: SavedJobStatus
  ) => {
    setBusyJobId(saved.job_id);
    setFeedback(null);
    try {
      const notes = draftNotes[saved.job_id] ?? saved.notes;
      await onUpdateSavedJob(saved.job_id, nextStatus, notes);
      setFeedback(`Updated status to "${STATUS_LABELS[nextStatus]}".`);
    } finally {
      setBusyJobId(null);
    }
  };

  const handleSaveNotes = async (saved: SavedJob) => {
    setBusyJobId(saved.job_id);
    setFeedback(null);
    try {
      const notes = draftNotes[saved.job_id] ?? saved.notes;
      await onUpdateSavedJob(saved.job_id, saved.status, notes);
      setFeedback("Saved application notes.");
    } finally {
      setBusyJobId(null);
    }
  };

  const handleRemove = async (jobId: string) => {
    setBusyJobId(jobId);
    setFeedback(null);
    try {
      await onDeleteSavedJob(jobId);
      setFeedback("Removed job from tracker.");
    } finally {
      setBusyJobId(null);
    }
  };

  return (
    <section className="space-y-5">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Application Tracker
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Track your saved roles, application stages, and personal notes.
            JobHunter does not submit applications automatically.
          </p>
        </div>
        {feedback && (
          <span
            role="status"
            className="text-xs font-medium text-emerald-700"
          >
            {feedback}
          </span>
        )}
      </div>

      {/* Status Filter Pills */}
      <div className="flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => setStatusFilter("all")}
          className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
            statusFilter === "all"
              ? "border-slate-900 bg-slate-900 text-white"
              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
          }`}
        >
          All ({savedJobs.length})
        </button>
        {SAVED_JOB_STATUSES.map((status) => {
          const count = savedJobs.filter((item) => item.status === status).length;
          return (
            <button
              key={status}
              type="button"
              onClick={() => setStatusFilter(status)}
              className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                statusFilter === status
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {STATUS_LABELS[status]} ({count})
            </button>
          );
        })}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <ClipboardList className="mx-auto h-7 w-7 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-900">
            {savedJobs.length === 0
              ? "No saved jobs yet"
              : "No tracked applications in this stage"}
          </p>
          <p className="mt-1 text-xs text-slate-600">
            Save roles from the Jobs tab to track progress and keep private notes.
          </p>
          {savedJobs.length === 0 && (
            <button
              type="button"
              onClick={onBrowseJobs}
              className="mt-4 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-medium text-white hover:bg-slate-800"
            >
              Browse Jobs
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((saved) => {
            const job = jobsById.get(saved.job_id);
            const currentNotes = draftNotes[saved.job_id] ?? saved.notes;
            const notesDirty = currentNotes !== saved.notes;
            const busy = busyJobId === saved.job_id;

            return (
              <article
                key={saved.job_id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <TrackerStatusBadge status={saved.status} />
                      {job && (
                        <SponsorshipBadge status={job.sponsorship_status} />
                      )}
                    </div>
                    <h2 className="text-base font-semibold text-slate-900">
                      {job && isSafeHttpsUrl(job.apply_url) ? (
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
                        job?.title ?? `Job ${saved.job_id}`
                      )}
                    </h2>
                    <div className="text-xs text-slate-600">
                      {job?.employer?.name ?? "Unknown Employer"}
                      {job?.location ? ` · ${job.location}` : ""}
                      {" · "}Updated {formatTimestamp(saved.updated_at)}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      aria-label={`Application status for ${job?.title ?? saved.job_id}`}
                      value={saved.status}
                      disabled={busy}
                      onChange={(e) =>
                        void handleStatusChange(
                          saved,
                          e.target.value as SavedJobStatus
                        )
                      }
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 focus:border-slate-900 focus:outline-none"
                    >
                      {SAVED_JOB_STATUSES.map((status) => (
                        <option key={status} value={status}>
                          {STATUS_LABELS[status]}
                        </option>
                      ))}
                    </select>

                    {job && isSafeHttpsUrl(job.apply_url) && (
                      <a
                        href={job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        Portal
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}

                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleRemove(saved.job_id)}
                      aria-label={`Remove ${job?.title ?? saved.job_id} from tracker`}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Remove
                    </button>
                  </div>
                </div>

                <div className="mt-4 space-y-2">
                  <label
                    htmlFor={`notes-${saved.job_id}`}
                    className="block text-xs font-medium text-slate-700"
                  >
                    Private notes
                  </label>
                  <textarea
                    id={`notes-${saved.job_id}`}
                    rows={2}
                    value={currentNotes}
                    onChange={(e) =>
                      setDraftNotes((prev) => ({
                        ...prev,
                        [saved.job_id]: e.target.value,
                      }))
                    }
                    placeholder="Add recruiter contact, interview dates, or visa confirmation notes..."
                    className="block w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-slate-900 focus:outline-none"
                  />
                  <div className="flex justify-end">
                    <button
                      type="button"
                      disabled={busy || !notesDirty}
                      onClick={() => void handleSaveNotes(saved)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      <Save className="h-3.5 w-3.5" />
                      {busy ? "Saving..." : "Save Notes"}
                    </button>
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
