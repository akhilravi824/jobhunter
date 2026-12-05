import { useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FlaskConical,
  KeyRound,
  MailCheck,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { SUPABASE_URL } from "../lib/supabase";

type AuthMode = "signin" | "signup" | "reset";

export function AuthView() {
  const {
    isSupabaseReady,
    recoveryPending,
    sessionExpiredNotice,
    signIn,
    signUp,
    requestPasswordReset,
    updatePassword,
    enterDemoMode,
    clearSessionExpiredNotice,
  } = useAuth();

  const [mode, setMode] = useState<AuthMode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [confirmationEmail, setConfirmationEmail] = useState<string | null>(null);

  const resetFeedback = () => {
    setError(null);
    setInfoMessage(null);
    clearSessionExpiredNotice();
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    resetFeedback();

    if (recoveryPending) {
      if (password.length < 8) {
        setError("New password must be at least 8 characters.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
      setSubmitting(true);
      const res = await updatePassword(password);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
      } else {
        setInfoMessage(res.message ?? "Password updated.");
        setPassword("");
        setConfirmPassword("");
      }
      return;
    }

    if (!email.trim()) {
      setError("Please enter your email address.");
      return;
    }

    if (mode === "reset") {
      setSubmitting(true);
      const res = await requestPasswordReset(email);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
      } else {
        setInfoMessage(
          res.message ??
            "Password recovery link sent if an account matches that email."
        );
      }
      return;
    }

    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }

    setSubmitting(true);
    if (mode === "signup") {
      const res = await signUp(email, password);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
      } else if (res.confirmationRequired) {
        setConfirmationEmail(email.trim());
        setInfoMessage(res.message ?? "Email confirmation required.");
      } else {
        setInfoMessage(res.message ?? "Account created.");
      }
    } else {
      const res = await signIn(email, password);
      setSubmitting(false);
      if (res.error) {
        setError(res.error);
      }
    }
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-slate-50 px-4 py-12 sm:px-6 lg:px-8">
      <div className="mx-auto w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            JobHunter
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Visa-aware job discovery backed by verified employer listings
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
          {sessionExpiredNotice && (
            <div
              role="alert"
              className="mb-4 flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
              <span>{sessionExpiredNotice}</span>
            </div>
          )}

          {!isSupabaseReady && (
            <div className="mb-5 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
              <p className="font-semibold text-slate-900">
                Supabase publishable key not configured
              </p>
              <p className="mt-1 leading-relaxed">
                Set <code className="rounded bg-slate-200 px-1">VITE_SUPABASE_URL</code>{" "}
                (default: <span className="font-mono">{SUPABASE_URL}</span>) and{" "}
                <code className="rounded bg-slate-200 px-1">
                  VITE_SUPABASE_PUBLISHABLE_KEY
                </code>{" "}
                in your hosting environment variables (or{" "}
                <code className="rounded bg-slate-200 px-1">frontend/.env.local</code>{" "}
                locally) to enable live authentication. Never use a service-role
                key in browser config.
              </p>
            </div>
          )}

          {confirmationEmail ? (
            <div className="space-y-4 text-center">
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-50 text-emerald-700">
                <MailCheck className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-semibold text-slate-900">
                Confirm your email
              </h2>
              <p className="text-sm text-slate-600">
                We sent a confirmation link to{" "}
                <span className="font-medium text-slate-900">
                  {confirmationEmail}
                </span>
                . Open the link to verify your account, then return here to sign in.
              </p>
              <button
                type="button"
                onClick={() => {
                  setConfirmationEmail(null);
                  setMode("signin");
                  resetFeedback();
                }}
                className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800"
              >
                Back to Sign In
              </button>
            </div>
          ) : recoveryPending ? (
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="flex items-center gap-2 text-slate-900">
                <KeyRound className="h-5 w-5 text-slate-700" />
                <h2 className="text-lg font-semibold">Set a new password</h2>
              </div>
              <p className="text-sm text-slate-600">
                Your recovery session is active. Choose a new password to regain
                access to your account.
              </p>
              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
                >
                  {error}
                </div>
              )}
              {infoMessage && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
                  {infoMessage}
                </div>
              )}
              <div>
                <label
                  htmlFor="new-password"
                  className="block text-sm font-medium text-slate-700"
                >
                  New password
                </label>
                <input
                  id="new-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-slate-900 focus:outline-none"
                />
              </div>
              <div>
                <label
                  htmlFor="confirm-password"
                  className="block text-sm font-medium text-slate-700"
                >
                  Confirm new password
                </label>
                <input
                  id="confirm-password"
                  type="password"
                  required
                  minLength={8}
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-slate-900 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                {submitting ? "Updating password..." : "Update password"}
              </button>
            </form>
          ) : (
            <>
              <div className="mb-5 grid grid-cols-2 rounded-lg bg-slate-100 p-1 text-sm font-medium">
                <button
                  type="button"
                  onClick={() => {
                    setMode("signin");
                    resetFeedback();
                  }}
                  className={`rounded-md py-1.5 transition ${
                    mode === "signin"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMode("signup");
                    resetFeedback();
                  }}
                  className={`rounded-md py-1.5 transition ${
                    mode === "signup"
                      ? "bg-white text-slate-900 shadow-xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  Create Account
                </button>
              </div>

              {error && (
                <div
                  role="alert"
                  className="mb-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{error}</span>
                </div>
              )}

              {infoMessage && (
                <div className="mb-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                  <span>{infoMessage}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label
                    htmlFor="auth-email"
                    className="block text-sm font-medium text-slate-700"
                  >
                    Email address
                  </label>
                  <input
                    id="auth-email"
                    type="email"
                    autoComplete="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-slate-900 focus:outline-none"
                  />
                </div>

                {mode !== "reset" && (
                  <div>
                    <div className="flex items-center justify-between">
                      <label
                        htmlFor="auth-password"
                        className="block text-sm font-medium text-slate-700"
                      >
                        Password
                      </label>
                      {mode === "signin" && (
                        <button
                          type="button"
                          onClick={() => {
                            setMode("reset");
                            resetFeedback();
                          }}
                          className="text-xs font-medium text-slate-600 hover:text-slate-900"
                        >
                          Forgot password?
                        </button>
                      )}
                    </div>
                    <input
                      id="auth-password"
                      type="password"
                      autoComplete={
                        mode === "signup" ? "new-password" : "current-password"
                      }
                      required
                      minLength={6}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2 text-sm shadow-xs focus:border-slate-900 focus:outline-none"
                    />
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting || !isSupabaseReady}
                  className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {submitting
                    ? "Please wait..."
                    : mode === "signin"
                      ? "Sign In"
                      : mode === "signup"
                        ? "Create Account"
                        : "Send Recovery Link"}
                </button>

                {mode === "reset" && (
                  <button
                    type="button"
                    onClick={() => {
                      setMode("signin");
                      resetFeedback();
                    }}
                    className="w-full text-center text-xs font-medium text-slate-600 hover:text-slate-900"
                  >
                    Return to Sign In
                  </button>
                )}
              </form>
            </>
          )}

          {import.meta.env.VITE_HIDE_DEMO_BUTTON !== "true" && (
            <div className="mt-6 border-t border-slate-200 pt-5">
              <p className="mb-2.5 text-xs text-slate-500">
                Want to inspect the UI with local fixture data (no live Supabase
                connection or scraped jobs)?
              </p>
              <button
                type="button"
                onClick={enterDemoMode}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
              >
                <FlaskConical className="h-4 w-4 text-amber-600" />
                Launch Demo Mode (Fixture Data)
              </button>
            </div>
          )}
        </div>

        <p className="mt-5 text-center text-xs text-slate-500">
          Staging MVP — Authenticated users access only shared read-only job
          catalogs and their own profile/tracker rows via Supabase RLS.
        </p>
      </div>
    </div>
  );
}
