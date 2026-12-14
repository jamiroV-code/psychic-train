import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { CollectionStatus } from "@/components/pair-trading/status/CollectionStatus";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { fetchError, forbiddenIn, sectionResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { Sourced } from "@/lib/types/pair-trading/common";
import type { CollectionResponse, IntervalCoverage } from "@/lib/types/pair-trading/collection";

const PROV = {
  source_id: "binance-spot", source_label: "Binance spot", venue: "Binance spot",
  observed_at: "2026-11-20T12:00:00Z", fetched_at: "2026-11-20T12:01:00Z", unit: null, quote: null,
  fx_source_id: null, fx_observed_at: null,
};

function ok<T>(value: T): Sourced<T> {
  return { value, state: "ok", reason: "", prov: PROV, unavailable_since: null };
}

function none<T>(state: Sourced<T>["state"]): Sourced<T> {
  return { value: null, state, reason: "no bars stored yet", prov: null, unavailable_since: null };
}

function iv(interval: IntervalCoverage["interval"], over: Partial<IntervalCoverage> = {}): IntervalCoverage {
  return { interval, covered: 3, total: 4, first_bar: ok("2026-10-20T00:00:00Z"), last_bar: ok("2026-11-20T11:59:00Z"),
           gap_count: ok(2), ...over };
}

function empty(interval: IntervalCoverage["interval"], state: Sourced<string>["state"] = "not-collected-yet") {
  return iv(interval, { covered: 0, first_bar: none(state), last_bar: none(state), gap_count: none(state) });
}

const LONG_ERROR = "2026-11-20T21:50:12Z: bars-1m: bars 1m: 1 errors bitcoin binance-spot BTCUSDT 1m: write failed "
  + "OSError: [WinError 32] The process cannot access the file because it is being used by another process: "
  + "'C:\\Users\\jamir\\Documents\\my_site-pair-trading-cache\\pair_trading\\bars\\bitcoin\\binance-spot"
  + "\\BTCUSDT\\1m\\2026-11-20.parquet'";

function collection(): CollectionResponse {
  return {
    generated_at: "2026-11-20T12:02:00Z",
    sources: [],
    bar_sources: [
      { source_id: "binance-spot", label: "Binance spot", state: "ok", last_success_at: "2026-11-20T12:00:00Z",
        unavailable_since: null, intervals: [iv("1m"), iv("15m"), iv("1h"), iv("1d")] },
      { source_id: "bybit-spot", label: "Bybit spot", state: "not-collected-yet", last_success_at: null,
        unavailable_since: null, intervals: (["1m", "15m", "1h", "1d"] as const).map((i) => empty(i)) },
    ],
    conversion: [
      { quote: "USDT", reference_id: "usdt-usd", source_id: "kraken-spot", market: "USDTUSD", intervals: [iv("1m")] },
      { quote: "USDC", reference_id: "usdc-usd", source_id: null, market: null,
        intervals: [iv("1m", { covered: 0, first_bar: none("identity-unverified"),
                               last_bar: none("identity-unverified"), gap_count: none("identity-unverified") })] },
    ],
    budget: [
      { host: "api.binance.com", unit: "weight", share: 1200, window_seconds: 60, used: 86, halted_until: null,
        last_status: 200, month_share: null, month_used: null },
      { host: "api.bybit.com", unit: "requests", share: 50, window_seconds: 5, used: 0,
        halted_until: "2026-11-20T12:10:00Z", last_status: 403, month_share: null, month_used: null },
      { host: "api.coingecko.com", unit: "requests", share: 50, window_seconds: 60, used: 1, halted_until: null,
        last_status: 200, month_share: 9500, month_used: 152 },
    ],
    collector: { state: "running", placement: "process", last_tick: "2026-11-20T12:01:50Z",
                 last_sweep: { "1m": "2026-11-20T12:00:00Z" }, last_error: null, last_notice: null },
  };
}

/** Opens the Collection disclosure, which is what loads `/collection` (UI spec 5.3). */
async function openCollection() {
  const details = (await screen.findByTestId("pt-collection")) as HTMLDetailsElement;
  details.open = true;
  fireEvent(details, new Event("toggle"));
}

async function show(data: CollectionResponse) {
  const out = render(<CollectionStatus fetchData={() => Promise.resolve(data)} />);
  await openCollection();
  await screen.findByTestId("pt-coll-collector");
  return out;
}

const failed = (status: number) => new PairTradingFetchError(
  { kind: "http", path: "/api/pair-trading/collection", status, timeoutMs: 10_000 },
  `API request failed: /api/pair-trading/collection -> ${status}`);

describe("CollectionStatus", () => {
  it("shows coverage, newest bar and gaps per source and interval", async () => {
    const { container } = await show(collection());
    const row = screen.getByTestId("pt-coll-binance-spot-1m");
    expect(row.textContent).toContain("3 of 4");
    expect(row.textContent).toContain("2026-11-20 11:59 UTC");
    expect(row.textContent).toContain("2");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("a missing figure in a source with bars still reads its state phrase, never blank or 0", async () => {
    const d = collection();
    d.bar_sources[0].intervals[3] = empty("1d");
    await show(d);
    const cells = screen.getByTestId("pt-coll-binance-spot-1d").querySelectorAll("td");
    expect([...cells].map((c) => c.textContent)).toEqual(
      ["0 of 4", "not collected yet", "not collected yet", "not collected yet"]);
  });

  it("a source with no bars in any interval is one line naming that state, not a grid", async () => {
    await show(collection());
    const line = screen.getByTestId("pt-coll-source-bybit-spot");
    expect(line.tagName).toBe("P");
    expect(line.textContent).toBe("Bybit spot: not collected yet (no bars for 1m, 15m, 1h, 1d)");
    expect(screen.queryByTestId("pt-coll-bybit-spot-1m")).toBeNull();
  });

  it("a cell shows its state only when it differs from the state in its source heading", async () => {
    const d = collection();
    d.bar_sources[0].state = "unavailable";
    d.bar_sources[0].unavailable_since = "2026-11-20T11:50:00Z";
    d.bar_sources[0].intervals[0].last_bar = { ...ok("2026-11-20T11:49:00Z"), state: "source-unavailable",
                                               unavailable_since: "2026-11-20T11:50:00Z" };
    d.bar_sources[0].intervals[1].last_bar = { ...ok("2026-11-20T09:45:00Z"), state: "stale" };
    await show(d);
    expect(screen.getByTestId("pt-coll-source-binance-spot").querySelector("caption")?.textContent).toContain(
      "unavailable since 2026-11-20 11:50 UTC");
    const one = screen.getByTestId("pt-coll-binance-spot-1m").querySelectorAll("td");
    expect(one[2].textContent).toBe("2026-11-20 11:49 UTC");                    // the heading already says so
    expect(screen.getByTestId("pt-coll-binance-spot-15m").querySelectorAll("td")[2].textContent).toBe(
      "2026-11-20 09:45 UTC (stale)");
  });

  it("a stale heading does not repeat stale in every cell", async () => {
    const d = collection();
    d.bar_sources[0].state = "stale";
    d.bar_sources[0].intervals = d.bar_sources[0].intervals.map((r) => ({
      ...r, first_bar: { ...r.first_bar, state: "stale" }, last_bar: { ...r.last_bar, state: "stale" },
      gap_count: { ...r.gap_count, state: "stale" } }));
    await show(d);
    const table = screen.getByTestId("pt-coll-source-binance-spot");
    expect(table.querySelector("caption")?.textContent).toContain("Binance spot: stale");
    expect(table.querySelector("tbody")?.textContent).not.toContain("stale");
  });

  it("tables are real tables with column and row headers and left-aligned headings", async () => {
    await show(collection());
    const table = screen.getByTestId("pt-coll-source-binance-spot");
    expect(table.querySelectorAll("thead th[scope=col]").length).toBe(5);
    expect(table.querySelectorAll("tbody th[scope=row]").length).toBe(4);
    expect(table.querySelector("caption")?.style.textAlign).toBe("left");
    expect((table.querySelector("td") as HTMLElement).style.padding).not.toBe("");
    const budget = screen.getByTestId("pt-coll-budget");
    expect([...budget.querySelectorAll("thead th")].map((th) => th.textContent)).toEqual(
      ["Host", "Used / share", "This month", "Halted until"]);
    const binance = screen.getByTestId("pt-coll-host-api.binance.com");
    expect([binance, screen.getByTestId("pt-coll-host-api.bybit.com")].map((r) => r.textContent?.match(/no monthly limit \([^)]*\)/)?.[0])).toEqual(["no monthly limit (per-minute limit only)", "no monthly limit (only the per-5 s limit)"]);
    expect(binance.textContent).toContain("not halted");
  });

  it("the last error is one short line; the full text is one expand away", async () => {
    const d = collection();
    d.collector.last_error = LONG_ERROR;
    const { container } = await show(d);
    const box = screen.getByTestId("pt-coll-last-error");
    expect(box.tagName).toBe("DETAILS");
    const line = box.querySelector("summary")?.textContent ?? "";
    expect(line).toContain("2026-11-20 21:50 UTC");
    expect(line).toContain("bars-1m");
    expect(line).toContain("OSError");
    expect(line).toContain("2026-11-20.parquet");
    expect(line).not.toContain("C:\\");
    expect(line.length).toBeLessThanOrEqual(200);
    expect(box.textContent).toContain("C:\\Users\\jamir\\Documents\\my_site-pair-trading-cache");
    expect(screen.getByTestId("pt-coll-collector").textContent).not.toContain("OSError");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("a halted host shows its halt time; the monthly allowance shows use against share", async () => {
    await show(collection());
    const host = screen.getByTestId("pt-coll-host-api.bybit.com");
    expect(host.dataset.halted).toBe("yes");
    expect(host.textContent).toContain("2026-11-20 12:10 UTC");
    expect(screen.getByTestId("pt-coll-host-api.coingecko.com").textContent).toContain("152 / 9500");
    expect(screen.getByTestId("pt-coll-host-api.binance.com").textContent).toContain("86 / 1200 weight per 60 s");
  });

  it("a stopped collector reads not running with its last tick", async () => {
    const d = collection();
    d.collector = { ...d.collector, state: "not-running" };
    await show(d);
    const c = screen.getByTestId("pt-coll-collector");
    expect(c.textContent).toContain("not running");
    expect(c.textContent).toContain("last tick 2026-11-20 12:01 UTC");
  });

  it("a never started collector says so", async () => {
    const d = collection();
    d.collector = { state: "not-started", placement: null, last_tick: null, last_sweep: {}, last_error: null,
                    last_notice: null };
    await show(d);
    expect(screen.getByTestId("pt-coll-collector").textContent).toBe("Collector not started");
  });

  it("a path written with doubled backslashes (a Python repr) is cut to its file name too", async () => {
    const d = collection();
    d.collector.last_error = "2026-11-20T21:09:36Z: backfill: PermissionError: [WinError 5] Access is denied: "
      + "'C:\\\\Users\\\\jamir\\\\cache\\\\_budget\\\\.api.binance.com.json.ky2m_uco.tmp' -> "
      + "'C:\\\\Users\\\\jamir\\\\cache\\\\_budget\\\\api.binance.com.json'";
    await show(d);
    expect(screen.getByTestId("pt-coll-last-error").querySelector("summary")?.textContent).toBe(
      "Last error 2026-11-20 21:09 UTC · backfill: PermissionError: [WinError 5] Access is denied: "
      + ".api.binance.com.json.ky2m_uco.tmp -> api.binance.com.json");
  });

  it("a conversion table names its source's state once, in the heading", async () => {
    const d = collection();
    d.sources = [{ source_id: "kraken-spot", label: "Kraken spot", family: "conversion", state: "stale",
                   last_success_at: "2026-11-20T11:53:00Z", unavailable_since: null, covered: 2, total: 2 }];
    d.conversion[0].intervals = [iv("1m", { first_bar: { ...ok("2026-10-20T21:01:00Z"), state: "stale" },
                                            last_bar: { ...ok("2026-11-20T11:53:00Z"), state: "stale" },
                                            gap_count: { ...ok(47), state: "stale" } })];
    await show(d);
    const t = screen.getByTestId("pt-coll-fx-USDT");
    expect(t.querySelector("caption")?.textContent).toBe(
      "USDT to US dollar: kraken-spot USDTUSD · stale · last sweep 2026-11-20 11:53 UTC");
    expect(t.querySelector("tbody")?.textContent).not.toContain("stale");
  });

  it("a collector notice is shown on its own, apart from the last error", async () => {
    const d = collection();
    d.collector.last_notice = "2026-11-20T12:00:05Z: identity-probe-weekly: Demo key missing";
    await show(d);
    const n = screen.getByTestId("pt-coll-last-notice").querySelector("summary")?.textContent ?? "";
    expect(n).toBe("Last notice 2026-11-20 12:00 UTC · identity-probe-weekly: Demo key missing");
    expect(screen.queryByTestId("pt-coll-last-error")).toBeNull();
  });

  it("a quote without conversion reads conversion unavailable", async () => {
    await show(collection());
    expect(screen.getByTestId("pt-coll-fx-USDC").textContent).toBe(
      "USDC to US dollar: conversion unavailable (identity unverified for 1m)");
    expect(screen.getByTestId("pt-coll-fx-USDT").textContent).toContain("kraken-spot USDTUSD");
  });

  it("loads nothing until the disclosure opens", async () => {
    const fetchData = vi.fn(() => Promise.resolve(collection()));
    render(<CollectionStatus fetchData={fetchData} />);
    await screen.findByTestId("pt-collection");
    expect(fetchData).not.toHaveBeenCalled();
    await openCollection();
    await screen.findByTestId("pt-coll-collector");
    expect(fetchData).toHaveBeenCalledTimes(1);
  });

  it("an API error keeps the last data with a dated plain-language note", async () => {
    let n = 0;
    const fetchData = () => (n++ === 0 ? Promise.resolve(collection()) : Promise.reject(failed(503)));
    render(<CollectionStatus fetchData={fetchData} />);
    await openCollection();
    fireEvent.click(await screen.findByTestId("pt-coll-refresh"));
    const note = await screen.findByTestId("pt-coll-error");
    expect(note.textContent).toContain("Collection status did not load: the server answered with an error.");
    expect(note.textContent).toContain("Showing the data loaded at 2026-11-20 12:02 UTC.");
    expect(screen.getByTestId("pt-coll-binance-spot-1m").textContent).toContain("3 of 4");
  });

  it("a first failed request says so without data", async () => {
    render(<CollectionStatus fetchData={() => Promise.reject(failed(500))} />);
    await openCollection();
    const note = await screen.findByTestId("pt-coll-error");
    expect(note.textContent).toContain("did not load");
    expect(note.querySelector("dl")?.textContent).toContain("500");
  });

  it("Retry on a failed load fetches once more and shows the collection", async () => {
    const fetchData = vi.fn()
      .mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/collection"))
      .mockResolvedValue(collection());
    render(<CollectionStatus fetchData={fetchData} />);
    await openCollection();
    const note = await screen.findByTestId("pt-coll-error");
    expect(fetchData).toHaveBeenCalledTimes(1);
    fireEvent.click(note.querySelector("button")!);
    await screen.findByTestId("pt-coll-collector");
    expect(fetchData).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-coll-error")).toBeNull();
  });

  it("is mounted inside the section status panel", async () => {
    render(<SectionStatus fetchData={() => Promise.resolve(sectionResponse())}
                          fetchCollection={() => Promise.resolve(collection())} />);
    expect(await screen.findByTestId("pt-collection")).toBeTruthy();
  });

  it("names a conversion source's closed reason code with its phrase (B-l)", async () => {
    const data = collection();
    data.sources = [{ source_id: "kraken-spot", label: "Kraken", family: "conversion", state: "ok",
                      last_success_at: "2026-11-20T12:00:00Z", unavailable_since: null, covered: 1, total: 1,
                      reason: "rate_limited" }];
    await show(data);
    expect(screen.getByTestId("pt-coll-fx-USDT").textContent).toContain("· rate limited");
  });
});
