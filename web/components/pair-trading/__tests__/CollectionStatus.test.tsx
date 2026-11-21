import { describe, expect, it } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { CollectionStatus } from "@/components/pair-trading/status/CollectionStatus";
import { SectionStatus } from "@/components/pair-trading/status/SectionStatus";
import { forbiddenIn, sectionResponse } from "@/components/pair-trading/__tests__/fixtures";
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

function collection(): CollectionResponse {
  return {
    generated_at: "2026-11-20T12:02:00Z",
    sources: [],
    bar_sources: [
      { source_id: "binance-spot", label: "Binance spot", state: "ok", last_success_at: "2026-11-20T12:00:00Z",
        unavailable_since: null, intervals: [iv("1m"), iv("15m"), iv("1h"), iv("1d")] },
      { source_id: "bybit-spot", label: "Bybit spot", state: "not-collected-yet", last_success_at: null,
        unavailable_since: null,
        intervals: [iv("1m", { covered: 0, first_bar: none("not-collected-yet"), last_bar: none("not-collected-yet"),
                               gap_count: none("not-collected-yet") })] },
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

async function show(data: CollectionResponse) {
  const out = render(<CollectionStatus fetchData={() => Promise.resolve(data)} />);
  await screen.findByTestId("pt-collection");
  return out;
}

describe("CollectionStatus", () => {
  it("shows coverage, newest bar and gaps per source and interval", async () => {
    const { container } = await show(collection());
    const row = screen.getByTestId("pt-coll-binance-spot-1m");
    expect(row.textContent).toContain("3 of 4");
    expect(row.textContent).toContain("2026-11-20 11:59 UTC");
    expect(row.textContent).toContain("2");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("a source with no bars reads not collected yet, never 0", async () => {
    await show(collection());
    const row = screen.getByTestId("pt-coll-bybit-spot-1m");
    expect(row.textContent).toContain("not collected yet");
    expect(row.querySelectorAll("td")[4].textContent).toBe("not collected yet");
  });

  it("a stale source and a source unavailable since a time keep their dated last bar", async () => {
    const d = collection();
    d.bar_sources[0].state = "unavailable";
    d.bar_sources[0].unavailable_since = "2026-11-20T11:50:00Z";
    d.bar_sources[0].intervals[0].last_bar = { ...ok("2026-11-20T11:49:00Z"), state: "source-unavailable",
                                               unavailable_since: "2026-11-20T11:50:00Z" };
    d.bar_sources[0].intervals[1].last_bar = { ...ok("2026-11-20T09:45:00Z"), state: "stale" };
    await show(d);
    expect(screen.getByTestId("pt-coll-source-binance-spot").textContent).toContain(
      "unavailable since 2026-11-20 11:50 UTC");
    expect(screen.getByTestId("pt-coll-binance-spot-1m").textContent).toContain(
      "2026-11-20 11:49 UTC (source unavailable since 2026-11-20 11:50 UTC)");
    expect(screen.getByTestId("pt-coll-binance-spot-15m").textContent).toContain("(stale)");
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

  it("a collector notice is shown on its own, apart from the last error", async () => {
    const d = collection();
    d.collector.last_notice = "2026-11-20T12:00:05Z: identity-probe-weekly: Demo key missing";
    await show(d);
    const c = screen.getByTestId("pt-coll-collector").textContent;
    expect(c).toContain("last notice 2026-11-20T12:00:05Z: identity-probe-weekly: Demo key missing");
    expect(c).not.toContain("last error");
  });

  it("a quote without conversion reads conversion unavailable", async () => {
    await show(collection());
    expect(screen.getByTestId("pt-coll-fx-USDC").textContent).toContain("conversion unavailable");
    expect(screen.getByTestId("pt-coll-fx-USDT").textContent).toContain("kraken-spot USDTUSD");
    expect(screen.getByTestId("pt-coll-fx-USDC-1m").textContent).toContain("identity unverified");
  });

  it("an API error keeps the last data with a dated note", async () => {
    let n = 0;
    const fetchData = () => (n++ === 0 ? Promise.resolve(collection()) : Promise.reject(new Error("API -> 503")));
    render(<CollectionStatus fetchData={fetchData} />);
    await screen.findByTestId("pt-collection");
    fireEvent.click(screen.getByTestId("pt-coll-refresh"));
    const note = await screen.findByTestId("pt-coll-error");
    expect(note.textContent).toContain("API -> 503");
    expect(note.textContent).toContain("showing the data of 2026-11-20 12:02 UTC");
    expect(screen.getByTestId("pt-coll-binance-spot-1m").textContent).toContain("3 of 4");
  });

  it("a first failed request says so without data", async () => {
    render(<CollectionStatus fetchData={() => Promise.reject(new Error("API -> 500"))} />);
    expect((await screen.findByTestId("pt-coll-error")).textContent).toContain("500");
  });

  it("is mounted inside the section status panel", async () => {
    render(<SectionStatus fetchData={() => Promise.resolve(sectionResponse())}
                          fetchCollection={() => Promise.resolve(collection())} />);
    expect(await screen.findByTestId("pt-collection")).toBeTruthy();
  });
});
