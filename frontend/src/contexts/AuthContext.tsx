import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import type { Session } from "@supabase/supabase-js";
import { DEMO_USER_EMAIL, DEMO_USER_ID } from "../fixtures/demoData";
import {
  createDemoDataService,
  createSupabaseDataService,
  type DataService,
} from "../lib/dataService";
import { getSupabaseClient, isSupabaseConfigured } from "../lib/supabase";

export interface AuthUser {
  id: string;
  email: string;
  isDemo: boolean;
}

export interface AuthActionResult {
  error?: string;
  confirmationRequired?: boolean;
  message?: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  isDemoMode: boolean;
  isSupabaseReady: boolean;
  recoveryPending: boolean;
  sessionExpiredNotice: string | null;
  dataService: DataService | null;
  signIn: (email: string, password: string) => Promise<AuthActionResult>;
  signUp: (email: string, password: string) => Promise<AuthActionResult>;
  requestPasswordReset: (email: string) => Promise<AuthActionResult>;
  updatePassword: (newPassword: string) => Promise<AuthActionResult>;
  signOut: () => Promise<void>;
  enterDemoMode: () => void;
  exitDemoMode: () => void;
  notifySessionExpired: (message?: string) => void;
  clearSessionExpiredNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function isExplicitDemoRequested(): boolean {
  if ((import.meta.env.VITE_DEMO_MODE as string | undefined) === "true") {
    return true;
  }
  if (typeof window !== "undefined") {
    const params = new URLSearchParams(window.location.search);
    return params.get("demo") === "1" || params.get("demo") === "true";
  }
  return false;
}

function sessionToUser(session: Session | null): AuthUser | null {
  if (!session?.user) return null;
  return {
    id: session.user.id,
    email: session.user.email ?? "",
    isDemo: false,
  };
}

export function AuthProvider({
  children,
  initialDemoMode,
}: {
  children: ReactNode;
  initialDemoMode?: boolean;
}) {
  const [isDemoMode, setIsDemoMode] = useState<boolean>(
    () => initialDemoMode ?? isExplicitDemoRequested()
  );
  const [session, setSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState<boolean>(() => !isDemoMode && isSupabaseConfigured);
  const [recoveryPending, setRecoveryPending] = useState<boolean>(false);
  const [sessionExpiredNotice, setSessionExpiredNotice] = useState<string | null>(null);

  const supabase = useMemo(() => getSupabaseClient(), []);
  const demoService = useMemo(() => createDemoDataService(), []);
  const liveService = useMemo(
    () => (supabase ? createSupabaseDataService(supabase) : null),
    [supabase]
  );

  useEffect(() => {
    if (isDemoMode || !supabase) {
      setLoading(false);
      return;
    }

    let mounted = true;
    setLoading(true);

    supabase.auth
      .getSession()
      .then(({ data, error }) => {
        if (!mounted) return;
        if (error) {
          setSession(null);
          setSessionExpiredNotice(
            "Unable to restore your previous session. Please sign in again."
          );
        } else {
          setSession(data.session ?? null);
        }
        setLoading(false);
      })
      .catch(() => {
        if (!mounted) return;
        setSession(null);
        setLoading(false);
      });

    const { data: listener } = supabase.auth.onAuthStateChange(
      (event, nextSession) => {
        if (!mounted) return;

        if (event === "PASSWORD_RECOVERY") {
          setRecoveryPending(true);
          setSession(nextSession);
          return;
        }

        if (event === "SIGNED_OUT") {
          setRecoveryPending(false);
          setSession(null);
          return;
        }

        if (event === "TOKEN_REFRESHED" && !nextSession) {
          setSession(null);
          setSessionExpiredNotice(
            "Your session expired and could not be refreshed. Please sign in again."
          );
          return;
        }

        setSession(nextSession);
      }
    );

    return () => {
      mounted = false;
      listener.subscription.unsubscribe();
    };
  }, [isDemoMode, supabase]);

  const user = useMemo<AuthUser | null>(() => {
    if (isDemoMode) {
      return {
        id: DEMO_USER_ID,
        email: DEMO_USER_EMAIL,
        isDemo: true,
      };
    }
    return sessionToUser(session);
  }, [isDemoMode, session]);

  const dataService = useMemo<DataService | null>(() => {
    if (isDemoMode) return demoService;
    return liveService;
  }, [isDemoMode, demoService, liveService]);

  const signIn = useCallback(
    async (email: string, password: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return {
          error:
            "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY or launch explicit Demo Mode.",
        };
      }
      setSessionExpiredNotice(null);
      const { error } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      });
      if (error) {
        return { error: error.message };
      }
      return {};
    },
    [supabase]
  );

  const signUp = useCallback(
    async (email: string, password: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return {
          error:
            "Supabase is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY.",
        };
      }
      setSessionExpiredNotice(null);
      const emailRedirectTo =
        typeof window !== "undefined" ? window.location.origin : undefined;

      const { data, error } = await supabase.auth.signUp({
        email: email.trim(),
        password,
        options: { emailRedirectTo },
      });

      if (error) {
        return { error: error.message };
      }

      if (data.user && !data.session) {
        return {
          confirmationRequired: true,
          message:
            "Check your inbox and confirm your email address before signing in.",
        };
      }

      return { message: "Account created." };
    },
    [supabase]
  );

  const requestPasswordReset = useCallback(
    async (email: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { error: "Supabase is not configured." };
      }
      const redirectTo =
        typeof window !== "undefined" ? window.location.origin : undefined;
      const { error } = await supabase.auth.resetPasswordForEmail(
        email.trim(),
        { redirectTo }
      );
      if (error) {
        return { error: error.message };
      }
      return {
        message:
          "If an account exists for that email, a password recovery link has been sent.",
      };
    },
    [supabase]
  );

  const updatePassword = useCallback(
    async (newPassword: string): Promise<AuthActionResult> => {
      if (!supabase) {
        return { error: "Supabase is not configured." };
      }
      const { error } = await supabase.auth.updateUser({
        password: newPassword,
      });
      if (error) {
        return { error: error.message };
      }
      setRecoveryPending(false);
      return { message: "Your password has been updated." };
    },
    [supabase]
  );

  const signOut = useCallback(async () => {
    setSessionExpiredNotice(null);
    setRecoveryPending(false);
    if (isDemoMode) {
      setIsDemoMode(false);
      return;
    }
    if (supabase) {
      await supabase.auth.signOut();
    }
    setSession(null);
  }, [isDemoMode, supabase]);

  const enterDemoMode = useCallback(() => {
    setSessionExpiredNotice(null);
    setRecoveryPending(false);
    setIsDemoMode(true);
  }, []);

  const exitDemoMode = useCallback(() => {
    setIsDemoMode(false);
  }, []);

  const notifySessionExpired = useCallback(
    (message = "Your session has expired. Please sign in again.") => {
      setSession(null);
      setSessionExpiredNotice(message);
    },
    []
  );

  const clearSessionExpiredNotice = useCallback(() => {
    setSessionExpiredNotice(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      isDemoMode,
      isSupabaseReady: isSupabaseConfigured,
      recoveryPending,
      sessionExpiredNotice,
      dataService,
      signIn,
      signUp,
      requestPasswordReset,
      updatePassword,
      signOut,
      enterDemoMode,
      exitDemoMode,
      notifySessionExpired,
      clearSessionExpiredNotice,
    }),
    [
      user,
      loading,
      isDemoMode,
      recoveryPending,
      sessionExpiredNotice,
      dataService,
      signIn,
      signUp,
      requestPasswordReset,
      updatePassword,
      signOut,
      enterDemoMode,
      exitDemoMode,
      notifySessionExpired,
      clearSessionExpiredNotice,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
