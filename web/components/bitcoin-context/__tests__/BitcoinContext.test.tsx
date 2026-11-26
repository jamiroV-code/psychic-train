import { afterEach, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { BitcoinContext } from "../BitcoinContext";
import * as api from "@/lib/api/bitcoin-context";
import type { BitcoinContextResponse } from "@/lib/types/bitcoin-context";
vi.mock("@/lib/api/bitcoin-context", () => ({ fetchBitcoinContext: vi.fn() }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });

it("keeps an empty retained store unavailable without offering an invented reading", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue({ status: "unavailable", reason: "No retained generation", evidence: null, history: [], last_valid: null, collected_at: null });
  render(<BitcoinContext />);
  expect(await screen.findByText("No retained generation")).toBeVisible();
  expect(screen.getByTestId("context-score")).toHaveTextContent("—");
  expect(screen.queryByRole("button", { name: /confirm|approve/i })).toBeNull();
  expect(screen.getByRole("heading", { name: "Bitcoin Context" })).toBeVisible();
});

it("shows valid zero as a score and never bridges a missing historical day", async () => {
  const response: BitcoinContextResponse = { status: "ok", reason: null, collected_at: "2026-11-26T17:00:00Z", last_valid: null,
    evidence: { source_id: "test", algorithm: "test", method_hash: "method", semantic_digest: "evidence", data_day: "2026-11-25", evaluated_at: "2026-11-26T17:00:00Z", availability_basis: "first_seen", profile: "full-16", status: "ok", reason: null, score: 0, expected_weight: 9.16, available_weight: 9.16, provenance: [],
      components: [
        { id: "lth", label: "Long-term-holder loss share · 150d", description: "150-day cohort, not 155", weight: .4, value: 0, raw_value: 45.5, unit: "% of 150d cohort", status: "ok", reason: null, data_day: "2026-11-24", measurement_dates: {}, lag_days: 1, contribution: 0, availability_basis: "first_seen" },
        { id: "technical", label: "Technical structure", description: "Closed weekly and monthly features", weight: .85, value: 0, raw_value: null, unit: "normalized evidence", status: "ok", reason: null, data_day: "2026-10-31", measurement_dates: { weekly: "2026-11-22", monthly: "2026-10-31" }, lag_days: 25, contribution: 0, availability_basis: "first_seen" },
      ] },
    history: [{ data_day: "2026-11-23", score: 20, status: "ok", reason: null, profile: "full-16", expected_weight: 9.16, available_weight: 9.16, availability_basis: "modeled_lag" }, { data_day: "2026-11-24", score: null, status: "unavailable", reason: "Missing session", profile: "full-16", expected_weight: 9.16, available_weight: 8.11, availability_basis: "modeled_lag" }, { data_day: "2026-11-25", score: 0, status: "ok", reason: null, profile: "full-16", expected_weight: 9.16, available_weight: 9.16, availability_basis: "modeled_lag" }] };
  vi.mocked(api.fetchBitcoinContext).mockResolvedValue(response);
  const { container } = render(<BitcoinContext />);
  expect(await screen.findByText("Actually first seen")).toBeVisible();
  expect(screen.getByTestId("context-score")).toHaveTextContent("0.0/ 100");
  expect(screen.getByTestId("context-factor-technical")).toHaveTextContent("weekly: 2026-11-22");
  expect(screen.getByTestId("context-factor-technical")).toHaveTextContent("monthly: 2026-10-31");
  const paths = container.querySelectorAll("svg path");
  expect(paths).toHaveLength(2);
  expect([...paths].every(p => !p.getAttribute("d")?.includes("L"))).toBe(true);
  fireEvent.change(screen.getByRole("slider"), { target: { value: "1" } });
  expect(screen.getByText(/2026-11-24 · Unavailable/)).toHaveTextContent("Missing session");
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "not matching" } });
  expect(screen.getByText("No factors match this filter.")).toBeVisible();
});

it("does not display a previous success after the reload fails", async () => {
  vi.mocked(api.fetchBitcoinContext).mockResolvedValueOnce({ status: "unavailable", reason: "Initial empty", evidence: null, history: [], last_valid: null, collected_at: null }).mockRejectedValueOnce(new Error("Read failed"));
  render(<BitcoinContext />);
  await screen.findByText("Initial empty");
  fireEvent.click(screen.getByRole("button", { name: "Reload retained data" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Read failed");
  expect(screen.queryByText("Initial empty")).toBeNull();
});
