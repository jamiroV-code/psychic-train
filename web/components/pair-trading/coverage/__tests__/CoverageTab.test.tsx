// PT-UI-2c1 step 6: the Coverage tab (D-P2c-5; UI-18, UI-56; P2c1-7 to P2c1-9). Stored of expected per interval with
// the retention, phrases for missing values (never 0), no control acting on the collector, `/collection` only when
// its disclosure opens, one note for a failed `/coverage`.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { forbiddenIn, fetchError } from "@/components/pair-trading/__tests__/fixtures";
import { CoverageTab, intervalName } from "@/components/pair-trading/coverage/CoverageTab";
import type { CoinIntervalBars, CoverageResponse } from "@/lib/types/pair-trading/coverage";

const api = vi.hoisted(() => ({ collection: vi.fn() }));
vi.mock("@/lib/api/pair-trading/collection", () => ({ fetchCollection: api.collection }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(""),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

function iv(interval: CoinIntervalBars["interval"], over: Partial<CoinIntervalBars> = {}): CoinIntervalBars {
  const days = { "1m": 31, "15m": 90, "1h": 730, "1d": null }[interval];
  return { interval, source_id: "binance-usdm", state: "ok", first_bar: "2026-10-16T23:00:00Z",
           last_bar: "2026-11-16T22:09:00Z", stored: 11, expected: 44590, retention_days: days, gap_count: 2, ...over };
}
const MISSING = { state: "not-collected-yet" as const, first_bar: null, last_bar: null, stored: null, expected: null,
                  gap_count: null };

function answer(): CoverageResponse {
  return {
    generated_at: "2026-11-16T23:00:00Z",
    sources: [],
    coins: [
      { coin_id: "shiba-inu", symbol: "SHIB", state: "ok", source_id: "binance-usdm", market: "1000SHIBUSDT",
        intervals: [iv("1m"), iv("15m", { stored: 4, expected: 4 }), iv("1h", MISSING), iv("1d", { stored: 3, expected: 3 })],
        supply: { source_id: "curated-unlock-schedules",
                  coverage: { state: "no-schedule-in-source", covered_from: null, covered_to: null,
                              prov: { source_id: "curated-unlock-schedules", source_label: "x", observed_at: null,
                                      fetched_at: null } },
                  curation: { reason: "no-file", status: null, review_status: null, approved_on: null, batch: null,
                              checked_at: null } },
        governance: "not-mapped" },
      { coin_id: "pepe", symbol: "PEPE", state: "no-market-data-source", source_id: null, market: null, intervals: [],
        supply: null, governance: "mapped" },
    ],
    headline_families: [
      { family: "exchange", sources: ["bybit-announcements"], states: ["ok"], counted: true, count: 0 },
      { family: "protocol", sources: ["github-releases"], states: ["source-unavailable"], counted: false, count: null },
    ],
    window_from: "2026-09-11T12:00:00Z",
    window_to: "2026-12-10T12:00:00Z",
  } as CoverageResponse;
}

beforeEach(() => {
  api.collection.mockReset().mockReturnValue(new Promise(() => undefined));
});

describe("CoverageTab", () => {
  it("every interval cell reads stored of expected with its retention; missing reads its phrase, never 0", async () => {
    render(<CoverageTab fetchData={() => Promise.resolve(answer())} />);
    const one = await screen.findByTestId("pt-cov-SHIB-1m");
    expect(one).toHaveTextContent("11 of 44,590");
    expect(one).toHaveTextContent("kept 31 days");
    expect(one).toHaveAccessibleName(
      "SHIB 1m: 11 of 44,590 bars stored, kept 31 days, first bar 2026-10-16 23:00 UTC, last bar 2026-11-16 22:09 UTC, 2 gaps");
    expect(one.querySelector("meter")).toHaveAttribute("max", "44590");
    expect(screen.getByTestId("pt-cov-SHIB-15m")).toHaveTextContent("4 of 4kept 90 days");
    expect(screen.getByTestId("pt-cov-SHIB-1d")).toHaveTextContent("kept without limit");
    const h = screen.getByTestId("pt-cov-SHIB-1h");
    expect(h).toHaveTextContent("not collected yet");
    expect(h.textContent).not.toMatch(/\d+ of/);
    expect(screen.getByTestId("pt-cov-state-PEPE")).toHaveTextContent("no market data source");
    expect(screen.getByTestId("pt-cov-supply-SHIB")).toHaveTextContent("no schedule file");
    expect(screen.getByTestId("pt-cov-supply-PEPE")).toHaveTextContent("not in the supply list");
    expect(screen.getByTestId("pt-cov-gov-PEPE")).toHaveTextContent("space mapped");
    expect(screen.getByTestId("pt-cov-family-exchange")).toHaveTextContent("Exchange 0");     // a served 0 stays 0
    expect(screen.getByTestId("pt-cov-family-protocol")).toHaveTextContent("Protocol not counted (source unavailable)");
    expect(screen.getByTestId("pt-cov-families")).toHaveTextContent("Stored headlines, 2026-09-11 to 2026-12-10 12:00 UTC");
    expect(forbiddenIn(screen.getByTestId("pt-coverage"))).toEqual([]);
  });

  it("offers no control that acts on the collector; links to /system", async () => {
    render(<CoverageTab fetchData={() => Promise.resolve(answer())} />);
    await screen.findByTestId("pt-coverage-table");
    const tab = screen.getByTestId("pt-coverage");
    // the one disclosure summary ("Collection") opens telemetry; the coin names open the coin drawer; nothing else
    expect(within(tab).queryAllByRole("button").filter((b) => !b.hasAttribute("data-pt-coin-opener"))
      .map((b) => b.textContent)).toEqual([]);
    expect(tab.textContent).not.toMatch(/retry|re-run|collect now|restart/i);
    expect(screen.getByTestId("pt-cov-system-link")).toHaveAttribute("href", "/system");
  });

  it("/collection loads only when its disclosure opens", async () => {
    render(<CoverageTab fetchData={() => Promise.resolve(answer())} />);
    await screen.findByTestId("pt-coverage-table");
    expect(api.collection).not.toHaveBeenCalled();
    const details = screen.getByTestId("pt-collection") as HTMLDetailsElement;
    details.open = true;
    fireEvent(details, new Event("toggle"));
    await waitFor(() => expect(api.collection).toHaveBeenCalledTimes(1));
  });

  it("a failed /coverage shows one note and no table; Retry asks again", async () => {
    const fetchData = vi.fn().mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/coverage"))
      .mockResolvedValueOnce(answer());
    render(<CoverageTab fetchData={fetchData} />);
    const note = await screen.findByTestId("pt-coverage-error");
    expect(screen.getAllByRole("status").filter((n) => n.textContent?.includes("Coverage"))).toHaveLength(1);
    expect(screen.queryByTestId("pt-coverage-table")).toBeNull();
    fireEvent.click(within(note).getByRole("button", { name: /retry/i }));
    expect(await screen.findByTestId("pt-coverage-table")).toBeInTheDocument();
    expect(fetchData).toHaveBeenCalledTimes(2);
  });

  it("leaving the tab aborts the request", async () => {
    let signal: AbortSignal | undefined;
    const { unmount } = render(<CoverageTab fetchData={(s) => { signal = s; return new Promise(() => undefined); }} />);
    expect(screen.getByTestId("pt-coverage-loading")).toBeInTheDocument();
    unmount();
    expect(signal?.aborted).toBe(true);
  });

  it("names a missing interval with its retention", () => {
    expect(intervalName("SKY", iv("1h", MISSING))).toBe("SKY 1h: not collected yet, kept 730 days");
  });
});
