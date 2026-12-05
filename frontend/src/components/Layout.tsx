import {
  Briefcase,
  Building2,
  ClipboardList,
  FlaskConical,
  LogOut,
  RefreshCw,
  ShieldCheck,
  UserCog,
} from "lucide-react";
import type { ReactNode } from "react";
import { useAuth } from "../contexts/AuthContext";

export type AppTab = "jobs" | "employers" | "tracker" | "onboarding";

interface LayoutProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  savedCount: number;
  verifiedJobCount: number;
  employerCount: number;
  profileIncomplete: boolean;
  refreshing: boolean;
  onRefresh: () => void;
  children: ReactNode;
}

export function Layout({
  activeTab,
  onSelectTab,
  savedCount,
  verifiedJobCount,
  employerCount,
  profileIncomplete,
  refreshing,
  onRefresh,
  children,
}: LayoutProps) {
  const { user, isDemoMode, signOut, exitDemoMode } = useAuth();

  const navItems: Array<{
    id: AppTab;
    label: string;
    icon: typeof Briefcase;
    badge?: number | string;
  }> = [
    { id: "jobs", label: "Jobs", icon: Briefcase, badge: verifiedJobCount },
    {
      id: "employers",
      label: "Employer Coverage",
      icon: Building2,
      badge: employerCount,
    },
    { id: "tracker", label: "Tracker", icon: ClipboardList, badge: savedCount },
    {
      id: "onboarding",
      label: "Profile & Visa",
      icon: UserCog,
      badge: profileIncomplete ? "Setup" : undefined,
    },
  ];

  return (
    <div className="min-h-screen bg-slate-50">
      {isDemoMode && (
        <div
          role="status"
          className="border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
        >
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 shrink-0 text-amber-700" />
              <span>
                <strong>Demo Mode (Local Fixtures Only):</strong> Showing
                synthetic test data. No live database writes or real scraped jobs.
              </span>
            </div>
            <button
              type="button"
              onClick={exitDemoMode}
              className="rounded-md border border-amber-300 bg-white px-2.5 py-1 font-medium text-amber-900 hover:bg-amber-100"
            >
              Exit Demo Mode
            </button>
          </div>
        </div>
      )}

      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <div className="text-base font-bold leading-tight text-slate-900">
                JobHunter
              </div>
              <div className="text-xs text-slate-500">
                Visa-aware job discovery
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
              <span className="hidden sm:inline">Refresh</span>
            </button>

            <span className="hidden max-w-[180px] truncate text-xs text-slate-500 md:inline">
              {user?.email}
            </span>

            <button
              type="button"
              onClick={() => void signOut()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>{isDemoMode ? "Exit" : "Sign Out"}</span>
            </button>
          </div>
        </div>

        <nav
          aria-label="Primary"
          className="mx-auto flex max-w-6xl gap-1 overflow-x-auto px-4 sm:px-6"
        >
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`inline-flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium transition ${
                  active
                    ? "border-slate-900 text-slate-900"
                    : "border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
                {item.badge !== undefined && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs ${
                      active
                        ? "bg-slate-900 text-white"
                        : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">{children}</main>

      <footer className="border-t border-slate-200 bg-white py-4">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 text-xs text-slate-500 sm:px-6">
          <span>
            Sponsorship excerpts are conservative heuristics from employer job
            ads — not legal advice or hiring guarantees.
          </span>
          <span>Manual tracking only · No automated applications</span>
        </div>
      </footer>
    </div>
  );
}
