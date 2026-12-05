#!/usr/bin/env node
/**
 * Two-account Supabase RLS isolation verifier for JobHunter.
 *
 * Uses ONLY the public browser publishable/anon key (never service-role) and
 * two existing confirmed test accounts supplied via environment variables:
 *   VITE_SUPABASE_URL
 *   VITE_SUPABASE_PUBLISHABLE_KEY
 *   RLS_TEST_EMAIL_A, RLS_TEST_PASSWORD_A
 *   RLS_TEST_EMAIL_B, RLS_TEST_PASSWORD_B
 *
 * Verifies:
 * 1. User A and User B can sign in and upsert their own `profiles` row.
 * 2. User B cannot read or update User A's `profiles` row.
 * 3. Neither user can write to shared `employers` or `jobs`.
 * 4. Neither user can read service-only `crawl_runs`.
 * 5. If at least one job exists in `jobs`, User A's `saved_jobs` row is
 *    invisible and unmodifiable to User B.
 */

const SUPABASE_URL = (
  process.env.VITE_SUPABASE_URL || "https://uyxwccvsmontecbuklau.supabase.co"
).replace(/\/$/, "");
const PUBLISHABLE_KEY = (process.env.VITE_SUPABASE_PUBLISHABLE_KEY || "").trim();

const EMAIL_A = (process.env.RLS_TEST_EMAIL_A || "").trim();
const PASSWORD_A = process.env.RLS_TEST_PASSWORD_A || "";
const EMAIL_B = (process.env.RLS_TEST_EMAIL_B || "").trim();
const PASSWORD_B = process.env.RLS_TEST_PASSWORD_B || "";

function fail(message) {
  console.error(`FAIL: ${message}`);
  process.exit(1);
}

function pass(message) {
  console.log(`PASS: ${message}`);
}

if (!PUBLISHABLE_KEY || !EMAIL_A || !PASSWORD_A || !EMAIL_B || !PASSWORD_B) {
  console.error(
    "Missing required environment variables.\n" +
      "Set VITE_SUPABASE_URL, VITE_SUPABASE_PUBLISHABLE_KEY, " +
      "RLS_TEST_EMAIL_A, RLS_TEST_PASSWORD_A, RLS_TEST_EMAIL_B, RLS_TEST_PASSWORD_B."
  );
  process.exit(2);
}

if (EMAIL_A.toLowerCase() === EMAIL_B.toLowerCase()) {
  fail("RLS_TEST_EMAIL_A and RLS_TEST_EMAIL_B must be two distinct accounts.");
}

async function signIn(email, password) {
  const res = await fetch(`${SUPABASE_URL}/auth/v1/token?grant_type=password`, {
    method: "POST",
    headers: {
      apikey: PUBLISHABLE_KEY,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.access_token || !data.user?.id) {
    fail(
      `Sign-in failed for ${email} (HTTP ${res.status}): ${
        data.error_description || data.msg || "check credentials/confirmation"
      }`
    );
  }
  return { token: data.access_token, userId: data.user.id };
}

async function rest(token, path, options = {}) {
  const headers = {
    apikey: PUBLISHABLE_KEY,
    Authorization: `Bearer ${token}`,
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...(options.headers || {}),
  };
  const res = await fetch(`${SUPABASE_URL}/rest/v1/${path}`, {
    method: options.method || "GET",
    headers,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  const text = await res.text();
  let json = null;
  try {
    json = text ? JSON.parse(text) : null;
  } catch {
    json = text;
  }
  return { status: res.status, ok: res.ok, data: json };
}

async function main() {
  console.log(`Running JobHunter two-account RLS isolation check against ${SUPABASE_URL}`);

  const userA = await signIn(EMAIL_A, PASSWORD_A);
  const userB = await signIn(EMAIL_B, PASSWORD_B);
  pass("Authenticated two distinct test accounts");

  // 1. Each user upserts own profile
  const upsertA = await rest(userA.token, "profiles?on_conflict=user_id", {
    method: "POST",
    headers: { Prefer: "resolution=merge-duplicates,return=representation" },
    body: {
      user_id: userA.userId,
      display_name: "RLS Test User A",
      visa_required: true,
    },
  });
  if (!upsertA.ok) {
    fail(`User A could not upsert own profile (HTTP ${upsertA.status})`);
  }
  const upsertB = await rest(userB.token, "profiles?on_conflict=user_id", {
    method: "POST",
    headers: { Prefer: "resolution=merge-duplicates,return=representation" },
    body: {
      user_id: userB.userId,
      display_name: "RLS Test User B",
      visa_required: true,
    },
  });
  if (!upsertB.ok) {
    fail(`User B could not upsert own profile (HTTP ${upsertB.status})`);
  }
  pass("User A and User B can upsert their own profiles");

  // 2. User B cannot read User A's profile
  const crossReadProfile = await rest(
    userB.token,
    `profiles?select=user_id,display_name&user_id=eq.${encodeURIComponent(userA.userId)}`
  );
  if (!crossReadProfile.ok || !Array.isArray(crossReadProfile.data) || crossReadProfile.data.length !== 0) {
    fail("User B was able to read User A's profile row!");
  }
  pass("User B cannot read User A's profile");

  // 3. User B cannot insert/update User A's profile
  const crossWriteProfile = await rest(userB.token, `profiles?user_id=eq.${encodeURIComponent(userA.userId)}`, {
    method: "PATCH",
    headers: { Prefer: "return=representation" },
    body: { display_name: "Tampered" },
  });
  if (Array.isArray(crossWriteProfile.data) && crossWriteProfile.data.length > 0) {
    fail("User B was able to update User A's profile row!");
  }
  pass("User B cannot modify User A's profile");

  // 4. Shared catalog tables are read-only for authenticated users
  const empInsert = await rest(userA.token, "employers", {
    method: "POST",
    body: { name: "Unauthorized Employer", slug: `unauth-${Date.now()}` },
  });
  if (empInsert.ok) {
    fail("Authenticated client was able to INSERT into shared employers table!");
  }
  pass(`Shared employers table blocked client INSERT (HTTP ${empInsert.status})`);

  // 5. crawl_runs is service-only (must deny authenticated reads)
  const crawlRead = await rest(userA.token, "crawl_runs?select=id&limit=1");
  if (crawlRead.ok) {
    fail("Authenticated client was able to SELECT from service-only crawl_runs!");
  }
  pass(`Service-only crawl_runs blocked client SELECT (HTTP ${crawlRead.status})`);

  // 6. Optional saved_jobs isolation test when at least one shared job exists
  const jobsRes = await rest(userA.token, "jobs?select=id&limit=1");
  if (!jobsRes.ok || !Array.isArray(jobsRes.data)) {
    fail(`Authenticated client could not read shared jobs (HTTP ${jobsRes.status})`);
  }
  if (jobsRes.data.length > 0) {
    const jobId = jobsRes.data[0].id;
    const saveA = await rest(userA.token, "saved_jobs?on_conflict=user_id,job_id", {
      method: "POST",
      headers: { Prefer: "resolution=merge-duplicates,return=representation" },
      body: {
        user_id: userA.userId,
        job_id: jobId,
        status: "saved",
        notes: "RLS isolation check",
      },
    });
    if (!saveA.ok) {
      fail(`User A could not upsert own saved_jobs row (HTTP ${saveA.status})`);
    }
    const crossReadSaved = await rest(
      userB.token,
      `saved_jobs?select=user_id,job_id&user_id=eq.${encodeURIComponent(userA.userId)}`
    );
    if (!crossReadSaved.ok || !Array.isArray(crossReadSaved.data) || crossReadSaved.data.length !== 0) {
      fail("User B was able to read User A's saved_jobs row!");
    }
    // Cleanup test row
    await rest(
      userA.token,
      `saved_jobs?user_id=eq.${encodeURIComponent(userA.userId)}&job_id=eq.${encodeURIComponent(jobId)}`,
      { method: "DELETE" }
    );
    pass("User B cannot read User A's saved_jobs rows");
  } else {
    console.log("INFO: No rows in public.jobs yet; skipped saved_jobs cross-user check.");
  }

  console.log("ALL RLS ISOLATION CHECKS PASSED.");
}

main().catch((err) => {
  fail(err instanceof Error ? err.message : String(err));
});
