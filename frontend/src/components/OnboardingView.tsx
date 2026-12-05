import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Save } from "lucide-react";
import type { Profile, ProfileUpsertInput } from "../types/contract";

interface OnboardingViewProps {
  userId: string;
  profile: Profile | null;
  onSaveProfile: (input: ProfileUpsertInput) => Promise<void>;
}

function parseListInput(raw: string): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const part of raw.split(",")) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    const key = trimmed.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      result.push(trimmed);
    }
  }
  return result;
}

export function OnboardingView({
  userId,
  profile,
  onSaveProfile,
}: OnboardingViewProps) {
  const [displayName, setDisplayName] = useState(profile?.display_name ?? "");
  const [targetRolesInput, setTargetRolesInput] = useState(
    profile?.target_roles.join(", ") ?? ""
  );
  const [skillsInput, setSkillsInput] = useState(
    profile?.skills.join(", ") ?? ""
  );
  const [locationsInput, setLocationsInput] = useState(
    profile?.preferred_locations.join(", ") ?? ""
  );
  const [visaRequired, setVisaRequired] = useState<boolean>(
    profile?.visa_required ?? true
  );
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  useEffect(() => {
    setDisplayName(profile?.display_name ?? "");
    setTargetRolesInput(profile?.target_roles.join(", ") ?? "");
    setSkillsInput(profile?.skills.join(", ") ?? "");
    setLocationsInput(profile?.preferred_locations.join(", ") ?? "");
    setVisaRequired(profile?.visa_required ?? true);
  }, [profile]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSavedNotice(null);

    setSaving(true);
    try {
      await onSaveProfile({
        user_id: userId,
        display_name: displayName.trim(),
        target_roles: parseListInput(targetRolesInput),
        skills: parseListInput(skillsInput),
        preferred_locations: parseListInput(locationsInput),
        visa_required: visaRequired,
      });
      setSavedNotice("Profile preferences saved to your account.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save profile preferences."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="mx-auto max-w-2xl space-y-5">
      <div>
        <h1 className="text-xl font-bold text-slate-900">
          Onboarding & Visa Preferences
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Personalize job matching and sponsorship defaults. Your profile is
          stored privately under your account via Supabase row-level security.
        </p>
      </div>

      <form
        onSubmit={handleSubmit}
        className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
      >
        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {savedNotice && (
          <div
            role="status"
            className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{savedNotice}</span>
          </div>
        )}

        <div>
          <label
            htmlFor="display-name"
            className="block text-sm font-medium text-slate-800"
          >
            Display name
          </label>
          <input
            id="display-name"
            type="text"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="e.g. Alex Rivera"
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
          />
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
          <label className="flex cursor-pointer items-start gap-3">
            <input
              type="checkbox"
              checked={visaRequired}
              onChange={(e) => setVisaRequired(e.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900"
            />
            <div>
              <div className="text-sm font-semibold text-slate-900">
                I require U.S. work visa sponsorship (now or in the future)
              </div>
              <p className="mt-0.5 text-xs text-slate-600">
                When enabled, Jobs defaults to Verified Eligible listings (open,
                full-time, verified source, and explicit offered, conditional, or
                H-1B transfer sponsorship evidence).
              </p>
            </div>
          </label>
        </div>

        <div>
          <label
            htmlFor="target-roles"
            className="block text-sm font-medium text-slate-800"
          >
            Target roles (comma-separated)
          </label>
          <input
            id="target-roles"
            type="text"
            value={targetRolesInput}
            onChange={(e) => setTargetRolesInput(e.target.value)}
            placeholder="Backend Engineer, Software Engineer, Data Engineer"
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
          />
          <p className="mt-1 text-xs text-slate-500">
            Used to highlight matching job titles in your feed.
          </p>
        </div>

        <div>
          <label
            htmlFor="skills"
            className="block text-sm font-medium text-slate-800"
          >
            Skills (comma-separated)
          </label>
          <input
            id="skills"
            type="text"
            value={skillsInput}
            onChange={(e) => setSkillsInput(e.target.value)}
            placeholder="Python, TypeScript, PostgreSQL, Distributed Systems"
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
          />
        </div>

        <div>
          <label
            htmlFor="preferred-locations"
            className="block text-sm font-medium text-slate-800"
          >
            Preferred U.S. locations (comma-separated)
          </label>
          <input
            id="preferred-locations"
            type="text"
            value={locationsInput}
            onChange={(e) => setLocationsInput(e.target.value)}
            placeholder="Austin, Seattle, New York, Remote"
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
          />
        </div>

        <div className="flex items-center justify-end gap-3 border-t border-slate-100 pt-4">
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </div>
      </form>
    </section>
  );
}
