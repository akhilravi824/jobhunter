import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { App } from "../App";

describe("JobHunter UI integration (explicit Demo Mode & Auth screen)", () => {
  it("shows authentication screen by default and does not silently load fixtures", () => {
    render(<App initialDemoMode={false} />);
    expect(screen.getByRole("heading", { name: "JobHunter" })).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Launch Demo Mode \(Fixture Data\)/i })
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Northstar Cloud Systems/i)
    ).not.toBeInTheDocument();
  });

  it("switches to explicit Demo Mode on opt-in, filters verified jobs, and navigates across all views", async () => {
    const user = userEvent.setup();
    render(<App initialDemoMode={false} />);

    // Explicitly opt into Demo Mode
    await user.click(
      screen.getByRole("button", { name: /Launch Demo Mode \(Fixture Data\)/i })
    );

    // Persistent Demo Mode banner must be visible
    expect(
      await screen.findByText(/Demo Mode \(Local Fixtures Only\)/i)
    ).toBeInTheDocument();

    // Verified eligible filter is on by default: 3 verified roles shown, unknown/denied/internship hidden
    expect(
      await screen.findByText(/Senior Backend Engineer — Distributed Storage/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Staff Software Engineer — Payments Core/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Senior Data Engineer — Telemetry Pipeline/i)
    ).toBeInTheDocument();
    expect(
      screen.queryByText(/Frontend Platform Engineer \(Unverified Sponsorship\)/i)
    ).not.toBeInTheDocument();
    expect(
      screen.queryByText(/Federal Cloud Security Engineer/i)
    ).not.toBeInTheDocument();

    // Verify undated job shows "Date not listed" instead of substituting first_seen_at
    expect(screen.getByText(/Posted: Date not listed/i)).toBeInTheDocument();

    // Unchecking verified filter reveals unknown, denied, and internship roles
    await user.click(screen.getByLabelText(/Verified eligible only/i));
    expect(
      screen.getByText(/Frontend Platform Engineer \(Unverified Sponsorship\)/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Federal Cloud Security Engineer/i)
    ).toBeInTheDocument();

    // Navigate to Employer Coverage
    await user.click(screen.getByRole("button", { name: /Employer Coverage/i }));
    expect(
      screen.getByRole("heading", { name: /Employer Coverage/i })
    ).toBeInTheDocument();
    expect(screen.getByText(/Northstar Cloud Systems/i)).toBeInTheDocument();
    expect(screen.getByText(/Apex BioLabs/i)).toBeInTheDocument();

    // Navigate to Tracker and update notes
    await user.click(screen.getByRole("button", { name: /Tracker/i }));
    expect(
      screen.getByRole("heading", { name: /Application Tracker/i })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/JobHunter does not submit applications automatically/i)
    ).toBeInTheDocument();

    // Navigate to Profile & Visa onboarding and save updated profile
    await user.click(screen.getByRole("button", { name: /Profile & Visa/i }));
    expect(
      screen.getByRole("heading", { name: /Onboarding & Visa Preferences/i })
    ).toBeInTheDocument();
    const nameInput = screen.getByLabelText(/Display name/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Akhil Test");
    await user.click(screen.getByRole("button", { name: /Save Profile/i }));
    await waitFor(() => {
      expect(
        screen.getByText(/Profile preferences saved to your account/i)
      ).toBeInTheDocument();
    });
  });
});
