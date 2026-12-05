import { describe, expect, it } from "vitest";
import { DEMO_EMPLOYERS, DEMO_JOBS, DEMO_PROFILE } from "../fixtures/demoData";
import {
  attachEmployers,
  compareJobsByPostedDateDesc,
  evaluateProfileMatch,
  filterAndSortJobs,
  formatIsoDate,
  isSafeHttpsUrl,
  isVerifiedEligibleJob,
} from "../lib/jobFilters";
import type { Job } from "../types/contract";

function makeJob(overrides: Partial<Job>): Job {
  return {
    id: "job-1",
    employer_id: DEMO_EMPLOYERS[0].id,
    requisition_id: "REQ-1",
    title: "Software Engineer",
    location: "Austin, TX",
    employment_type: "full_time",
    apply_url: "https://example.com/jobs/1",
    posted_date: "2026-12-01",
    sponsorship_status: "offered",
    sponsorship_evidence: "Visa sponsorship is available for this position",
    status: "open",
    verified_at: "2026-12-03T12:00:00Z",
    first_seen_at: "2026-12-01T12:00:00Z",
    ...overrides,
  };
}

describe("DATA_CONTRACT verified job eligibility filter", () => {
  it("accepts open full_time verified jobs with offered, conditional, or transfer_only sponsorship", () => {
    expect(isVerifiedEligibleJob(makeJob({ sponsorship_status: "offered" }))).toBe(true);
    expect(isVerifiedEligibleJob(makeJob({ sponsorship_status: "conditional" }))).toBe(true);
    expect(isVerifiedEligibleJob(makeJob({ sponsorship_status: "transfer_only" }))).toBe(true);
  });

  it("rejects unknown and denied sponsorship statuses", () => {
    expect(
      isVerifiedEligibleJob(
        makeJob({ sponsorship_status: "unknown", sponsorship_evidence: null })
      )
    ).toBe(false);
    expect(
      isVerifiedEligibleJob(
        makeJob({ sponsorship_status: "denied", sponsorship_evidence: "No sponsorship" })
      )
    ).toBe(false);
  });

  it("rejects non-full-time, non-open, or unverified jobs", () => {
    expect(isVerifiedEligibleJob(makeJob({ employment_type: "internship" }))).toBe(false);
    expect(isVerifiedEligibleJob(makeJob({ employment_type: "unknown" }))).toBe(false);
    expect(isVerifiedEligibleJob(makeJob({ status: "closed" }))).toBe(false);
    expect(isVerifiedEligibleJob(makeJob({ status: "unknown" }))).toBe(false);
    expect(isVerifiedEligibleJob(makeJob({ verified_at: null }))).toBe(false);
  });
});

describe("DATA_CONTRACT posted_date DESC NULLS LAST sorting", () => {
  it("sorts newest posted_date first and puts null posted_date last regardless of first_seen_at", () => {
    const olderPosted = makeJob({
      id: "older",
      title: "Older Role",
      posted_date: "2026-11-20",
      first_seen_at: "2026-11-20T00:00:00Z",
    });
    const newerPosted = makeJob({
      id: "newer",
      title: "Newer Role",
      posted_date: "2026-12-02",
      first_seen_at: "2026-12-02T00:00:00Z",
    });
    const undatedVeryRecentFirstSeen = makeJob({
      id: "undated",
      title: "Undated Role",
      posted_date: null,
      first_seen_at: "2026-12-03T23:59:59Z",
    });

    const sorted = [undatedVeryRecentFirstSeen, olderPosted, newerPosted].sort(
      compareJobsByPostedDateDesc
    );
    expect(sorted.map((j) => j.id)).toEqual(["newer", "older", "undated"]);
    expect(formatIsoDate(null)).toBe("Date not listed");
  });
});

describe("URL safety and profile matching", () => {
  it("only permits https:// external links", () => {
    expect(isSafeHttpsUrl("https://careers.example.com/job/1")).toBe(true);
    expect(isSafeHttpsUrl("http://careers.example.com/job/1")).toBe(false);
    expect(isSafeHttpsUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeHttpsUrl(null)).toBe(false);
  });

  it("matches jobs against profile target roles and preferred locations", () => {
    const joined = attachEmployers(DEMO_JOBS, DEMO_EMPLOYERS);
    const filtered = filterAndSortJobs(
      joined,
      {
        query: "",
        verifiedOnly: true,
        sponsorshipStatuses: [],
        employerId: "",
        profileMatchOnly: true,
      },
      DEMO_PROFILE
    );

    expect(filtered.length).toBe(3);
    expect(filtered.map((j) => j.requisition_id)).toEqual([
      "REQ-2026-101",
      "REQ-2026-204",
      "REQ-2026-309",
    ]);

    const match = evaluateProfileMatch(filtered[0], DEMO_PROFILE);
    expect(match.matchesProfile).toBe(true);
    expect(match.matchedRoles).toContain("Backend Engineer");
    expect(match.matchedLocations).toContain("Austin");
  });
});
