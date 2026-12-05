import { useMemo, useState } from "react";
import { Building2, ExternalLink, Search } from "lucide-react";
import { formatTimestamp, isSafeHttpsUrl } from "../lib/jobFilters";
import {
  COVERAGE_STATUSES,
  type CoverageStatus,
  type Employer,
  type Job,
} from "../types/contract";
import { CoverageBadge } from "./StatusBadge";

interface EmployersViewProps {
  employers: Employer[];
  jobs: Job[];
}

const COVERAGE_LABELS: Record<CoverageStatus, string> = {
  reviewed: "Reviewed",
  partial: "Partial",
  blocked: "Blocked",
  not_checked: "Not Checked",
};

export function EmployersView({ employers, jobs }: EmployersViewProps) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<CoverageStatus | "all">("all");

  const jobCountsByEmployer = useMemo(() => {
    const counts = new Map<string, number>();
    for (const job of jobs) {
      counts.set(job.employer_id, (counts.get(job.employer_id) ?? 0) + 1);
    }
    return counts;
  }, [jobs]);

  const summary = useMemo(() => {
    const counts: Record<CoverageStatus, number> = {
      reviewed: 0,
      partial: 0,
      blocked: 0,
      not_checked: 0,
    };
    for (const emp of employers) {
      counts[emp.coverage_status] = (counts[emp.coverage_status] ?? 0) + 1;
    }
    return counts;
  }, [employers]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return employers.filter((emp) => {
      if (statusFilter !== "all" && emp.coverage_status !== statusFilter) {
        return false;
      }
      if (!q) return true;
      return [emp.name, emp.slug, emp.sector ?? "", emp.ats ?? "", emp.coverage_note ?? ""]
        .join(" ")
        .toLowerCase()
        .includes(q);
    });
  }, [employers, query, statusFilter]);

  return (
    <section className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Employer Coverage</h1>
        <p className="mt-1 text-sm text-slate-600">
          Sanitized, read-only status of configured employer career portals. Blocked
          or partial crawls never close active jobs automatically.
        </p>
      </div>

      {/* Coverage summary cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {COVERAGE_STATUSES.map((status) => (
          <button
            key={status}
            type="button"
            onClick={() =>
              setStatusFilter((prev) => (prev === status ? "all" : status))
            }
            className={`rounded-xl border bg-white p-4 text-left transition ${
              statusFilter === status
                ? "border-slate-900 ring-1 ring-slate-900"
                : "border-slate-200 hover:border-slate-300"
            }`}
          >
            <div className="flex items-center justify-between">
              <CoverageBadge status={status} />
            </div>
            <div className="mt-2 text-2xl font-bold text-slate-900">
              {summary[status]}
            </div>
            <div className="text-xs text-slate-500">
              {COVERAGE_LABELS[status]} employers
            </div>
          </button>
        ))}
      </div>

      {/* Filter Bar */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="search"
            aria-label="Search employers"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search employer name, sector, ATS, or coverage notes..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-slate-900 focus:outline-none"
          />
        </div>
        {statusFilter !== "all" && (
          <button
            type="button"
            onClick={() => setStatusFilter("all")}
            className="rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Show all statuses
          </button>
        )}
      </div>

      {/* Employer Table / Cards */}
      {filtered.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <Building2 className="mx-auto h-7 w-7 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-900">
            No employers found
          </p>
          <p className="mt-1 text-xs text-slate-600">
            {employers.length === 0
              ? "No employers have been seeded into the shared catalog yet."
              : "Adjust your search or status filter to view other employers."}
          </p>
        </div>
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Employer</th>
                  <th className="px-4 py-3">Sector / ATS</th>
                  <th className="px-4 py-3">Coverage</th>
                  <th className="px-4 py-3">Catalog Roles</th>
                  <th className="px-4 py-3">Last Checked</th>
                  <th className="px-4 py-3">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((emp) => (
                  <tr key={emp.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3.5 align-top">
                      <div className="font-semibold text-slate-900">
                        {emp.name}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                        {emp.fortune_rank && (
                          <span>
                            Fortune #{emp.fortune_rank}
                            {emp.fortune_year ? ` (${emp.fortune_year})` : ""}
                          </span>
                        )}
                        {isSafeHttpsUrl(emp.career_url) && (
                          <a
                            href={emp.career_url ?? undefined}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-0.5 font-medium text-slate-700 hover:underline"
                          >
                            Careers
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 align-top text-xs text-slate-700">
                      <div>{emp.sector ?? "—"}</div>
                      <div className="mt-0.5 font-mono text-[11px] uppercase text-slate-500">
                        {emp.ats ?? "unspecified"}
                      </div>
                    </td>
                    <td className="px-4 py-3.5 align-top">
                      <CoverageBadge status={emp.coverage_status} />
                    </td>
                    <td className="px-4 py-3.5 align-top font-medium text-slate-800">
                      {jobCountsByEmployer.get(emp.id) ?? 0}
                    </td>
                    <td className="px-4 py-3.5 align-top text-xs text-slate-600">
                      {emp.last_checked_at
                        ? formatTimestamp(emp.last_checked_at)
                        : "Never"}
                    </td>
                    <td className="max-w-xs px-4 py-3.5 align-top text-xs text-slate-600">
                      {emp.coverage_note ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
