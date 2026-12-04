import { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import { AuthView } from "./components/AuthView";
import { EmployersView } from "./components/EmployersView";
import { JobsView } from "./components/JobsView";
import { Layout, type AppTab } from "./components/Layout";
import { OnboardingView } from "./components/OnboardingView";
import { TrackerView } from "./components/TrackerView";
import { AuthProvider, useAuth } from "./contexts/AuthContext";
import { SessionExpiredError } from "./lib/dataService";
import { attachEmployers, isVerifiedEligibleJob } from "./lib/jobFilters";
import type {
  Employer,
  Job,
  Profile,
  ProfileUpsertInput,
  SavedJob,
  SavedJobStatus,
} from "./types/contract";

function AuthenticatedWorkspace() {
  const { user, dataService, notifySessionExpired } = useAuth();
  const [activeTab, setActiveTab] = useState<AppTab>("jobs");
  const [employers, setEmployers] = useState<Employer[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [savedJobs, setSavedJobs] = useState<SavedJob[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [savingJobId, setSavingJobId] = useState<string | null>(null);

  const loadWorkspaceData = useCallback(
    async (isRefresh = false) => {
      if (!user || !dataService) return;
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);

      try {
        const [empRows, jobRows, profileRow, savedRows] = await Promise.all([
          dataService.fetchEmployers(),
          dataService.fetchJobs(),
          dataService.fetchProfile(user.id),
          dataService.fetchSavedJobs(user.id),
        ]);
        setEmployers(empRows);
        setJobs(jobRows);
        setProfile(profileRow);
        setSavedJobs(savedRows);
      } catch (err) {
        if (err instanceof SessionExpiredError) {
          notifySessionExpired(err.message);
          return;
        }
        setError(
          err instanceof Error
            ? err.message
            : "Unable to load workspace data from Supabase."
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [user, dataService, notifySessionExpired]
  );

  useEffect(() => {
    void loadWorkspaceData(false);
  }, [loadWorkspaceData]);

  const jobsWithEmployers = useMemo(
    () => attachEmployers(jobs, employers),
    [jobs, employers]
  );

  const jobsById = useMemo(
    () => new Map(jobsWithEmployers.map((job) => [job.id, job])),
    [jobsWithEmployers]
  );

  const savedJobsByJobId = useMemo(
    () => new Map(savedJobs.map((item) => [item.job_id, item])),
    [savedJobs]
  );

  const verifiedJobCount = useMemo(
    () => jobs.filter(isVerifiedEligibleJob).length,
    [jobs]
  );

  const profileIncomplete =
    !profile ||
    (!profile.display_name.trim() && profile.target_roles.length === 0);

  const handleSaveJob = async (jobId: string) => {
    if (!user || !dataService) return;
    setSavingJobId(jobId);
    setError(null);
    try {
      const saved = await dataService.upsertSavedJob({
        user_id: user.id,
        job_id: jobId,
        status: "saved",
        notes: "",
      });
      setSavedJobs((prev) => [
        saved,
        ...prev.filter((item) => item.job_id !== jobId),
      ]);
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        notifySessionExpired(err.message);
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to save job.");
    } finally {
      setSavingJobId(null);
    }
  };

  const handleUpdateSavedJob = async (
    jobId: string,
    status: SavedJobStatus,
    notes: string
  ) => {
    if (!user || !dataService) return;
    setError(null);
    try {
      const updated = await dataService.upsertSavedJob({
        user_id: user.id,
        job_id: jobId,
        status,
        notes,
      });
      setSavedJobs((prev) =>
        prev.map((item) => (item.job_id === jobId ? updated : item))
      );
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        notifySessionExpired(err.message);
        return;
      }
      setError(
        err instanceof Error ? err.message : "Failed to update saved job."
      );
    }
  };

  const handleDeleteSavedJob = async (jobId: string) => {
    if (!user || !dataService) return;
    setError(null);
    try {
      await dataService.deleteSavedJob(user.id, jobId);
      setSavedJobs((prev) => prev.filter((item) => item.job_id !== jobId));
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        notifySessionExpired(err.message);
        return;
      }
      setError(
        err instanceof Error ? err.message : "Failed to remove saved job."
      );
    }
  };

  const handleSaveProfile = async (input: ProfileUpsertInput) => {
    if (!dataService) return;
    try {
      const updated = await dataService.upsertProfile(input);
      setProfile(updated);
    } catch (err) {
      if (err instanceof SessionExpiredError) {
        notifySessionExpired(err.message);
        return;
      }
      throw err;
    }
  };

  if (!user) return null;

  return (
    <Layout
      activeTab={activeTab}
      onSelectTab={setActiveTab}
      savedCount={savedJobs.length}
      verifiedJobCount={verifiedJobCount}
      employerCount={employers.length}
      profileIncomplete={profileIncomplete}
      refreshing={refreshing}
      onRefresh={() => void loadWorkspaceData(true)}
    >
      {error && (
        <div
          role="alert"
          className="mb-4 flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadWorkspaceData(true)}
            className="shrink-0 rounded-md border border-rose-300 bg-white px-2.5 py-1 text-xs font-medium text-rose-800 hover:bg-rose-100"
          >
            Retry
          </button>
        </div>
      )}

      {loading ? (
        <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white py-16 text-slate-600">
          <Loader2 className="h-6 w-6 animate-spin text-slate-900" />
          <p className="mt-3 text-sm">Loading JobHunter workspace...</p>
        </div>
      ) : (
        <>
          {activeTab === "jobs" && (
            <JobsView
              jobs={jobsWithEmployers}
              employers={employers}
              profile={profile}
              savedJobsByJobId={savedJobsByJobId}
              savingJobId={savingJobId}
              onSaveJob={handleSaveJob}
              onOpenTracker={() => setActiveTab("tracker")}
            />
          )}
          {activeTab === "employers" && (
            <EmployersView employers={employers} jobs={jobs} />
          )}
          {activeTab === "tracker" && (
            <TrackerView
              savedJobs={savedJobs}
              jobsById={jobsById}
              onUpdateSavedJob={handleUpdateSavedJob}
              onDeleteSavedJob={handleDeleteSavedJob}
              onBrowseJobs={() => setActiveTab("jobs")}
            />
          )}
          {activeTab === "onboarding" && (
            <OnboardingView
              userId={user.id}
              profile={profile}
              onSaveProfile={handleSaveProfile}
            />
          )}
        </>
      )}
    </Layout>
  );
}

function AppShell() {
  const { user, loading, recoveryPending } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 text-slate-600">
        <Loader2 className="h-7 w-7 animate-spin text-slate-900" />
        <p className="mt-3 text-sm">Checking session...</p>
      </div>
    );
  }

  if (!user || recoveryPending) {
    return <AuthView />;
  }

  return <AuthenticatedWorkspace />;
}

export function App({ initialDemoMode }: { initialDemoMode?: boolean }) {
  return (
    <AuthProvider initialDemoMode={initialDemoMode}>
      <AppShell />
    </AuthProvider>
  );
}

export default App;
