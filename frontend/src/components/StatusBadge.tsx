import type {
  CoverageStatus,
  EmploymentType,
  SavedJobStatus,
  SponsorshipStatus,
} from "../types/contract";

const SPONSORSHIP_STYLES: Record<
  SponsorshipStatus,
  { label: string; className: string }
> = {
  offered: {
    label: "Sponsorship Offered",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  conditional: {
    label: "Conditional Sponsorship",
    className: "bg-sky-50 text-sky-800 border-sky-200",
  },
  transfer_only: {
    label: "H-1B Transfer Only",
    className: "bg-amber-50 text-amber-800 border-amber-200",
  },
  denied: {
    label: "No Sponsorship",
    className: "bg-rose-50 text-rose-800 border-rose-200",
  },
  unknown: {
    label: "Sponsorship Unknown",
    className: "bg-slate-100 text-slate-700 border-slate-200",
  },
};

const COVERAGE_STYLES: Record<
  CoverageStatus,
  { label: string; className: string }
> = {
  reviewed: {
    label: "Reviewed",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  partial: {
    label: "Partial",
    className: "bg-amber-50 text-amber-800 border-amber-200",
  },
  blocked: {
    label: "Blocked",
    className: "bg-rose-50 text-rose-800 border-rose-200",
  },
  not_checked: {
    label: "Not Checked",
    className: "bg-slate-100 text-slate-700 border-slate-200",
  },
};

const TRACKER_STYLES: Record<
  SavedJobStatus,
  { label: string; className: string }
> = {
  saved: {
    label: "Saved",
    className: "bg-slate-100 text-slate-800 border-slate-200",
  },
  applied: {
    label: "Applied",
    className: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  interviewing: {
    label: "Interviewing",
    className: "bg-amber-50 text-amber-800 border-amber-200",
  },
  offered: {
    label: "Offer Received",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  rejected: {
    label: "Rejected",
    className: "bg-rose-50 text-rose-800 border-rose-200",
  },
  withdrawn: {
    label: "Withdrawn",
    className: "bg-slate-100 text-slate-600 border-slate-200",
  },
};

const EMPLOYMENT_LABELS: Record<EmploymentType, string> = {
  full_time: "Full-time",
  part_time: "Part-time",
  contract: "Contract",
  temporary: "Temporary",
  internship: "Internship",
  unknown: "Type unknown",
};

export function SponsorshipBadge({ status }: { status: SponsorshipStatus }) {
  const cfg = SPONSORSHIP_STYLES[status];
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.className}`}
    >
      {cfg.label}
    </span>
  );
}

export function CoverageBadge({ status }: { status: CoverageStatus }) {
  const cfg = COVERAGE_STYLES[status];
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.className}`}
    >
      {cfg.label}
    </span>
  );
}

export function TrackerStatusBadge({ status }: { status: SavedJobStatus }) {
  const cfg = TRACKER_STYLES[status];
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.className}`}
    >
      {cfg.label}
    </span>
  );
}

export function EmploymentTypeLabel({ type }: { type: EmploymentType }) {
  return (
    <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
      {EMPLOYMENT_LABELS[type]}
    </span>
  );
}
