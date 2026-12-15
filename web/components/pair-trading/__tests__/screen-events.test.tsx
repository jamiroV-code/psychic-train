// PT-UI-2b2 step 4: group 4 from `GET /screen/events` (D-P2b2-4; P2b2-6, P2b2-7, P2b2-10). Requested only while group
// 4 is open, with the Screen's anchor and newest close and the shell's `tl_asof`; a change aborts the old request; a
// null count reads its phrase (never 0); "since <date>" before the cutoff; unlock dates in their precision; the size
// names its supply date; no countdown word; one note for a failed request.
import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { ScreenProvider } from "@/components/pair-trading/screen/ScreenProvider";
import { fetchError, identityResponse, shownText, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { ScreenEventsQuery } from "@/lib/api/pair-trading/screen-events";
import type { ScreenEventsResponse, ScreenEventsRow, ScreenResponse } from "@/lib/types/pair-trading/screen";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));
const ev = vi.hoisted(() => ({
  calls: [] as { q: ScreenEventsQuery; signal: AbortSignal | undefined }[],
  answer: null as null | ((q: ScreenEventsQuery) => Promise<ScreenEventsResponse>),
}));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace }),
}));
vi.mock("@/lib/api/pair-trading/universe", () => ({
  fetchIdentity: () => Promise.resolve(identityResponse()),
  fetchSection: vi.fn(),
  fetchUniverse: vi.fn(),
}));
vi.mock("@/lib/api/pair-trading/screen-events", () => ({
  fetchScreenEvents: (q: ScreenEventsQuery, signal?: AbortSignal) => {
    ev.calls.push({ q, signal });
    return ev.answer ? ev.answer(q) : new Promise(() => undefined);
  },
}));

const TIMES = ["2026-12-01T00:00:00Z", "2026-12-05T00:00:00Z", "2026-12-10T12:00:00Z"];

function screenData(anchor = TIMES[0]): ScreenResponse {
  return {
    generated_at: "2026-12-10T12:30:00Z", sources: [], tf: "1h", mode: "usd", times: [anchor, ...TIMES.slice(1)],
    anchor_resolved: { instant: anchor, kind: "month", requested: "month", rounded: false, tf: "1h" },
    lines: [], list: [], own_start_list: [], coverage: { shown: 0, hidden: 0, unavailable: 0, total: 5 },
    unavailable_by_state: {}, universe_as_of: "2026-11-16", btc_series: "btc-reference",
  };
}

const size = (value: number | null, state: "ok" | "missing" = "ok") => ({
  value, state, reason: "", unavailable_since: null,
  prov: value === null ? null : { source_id: "coingecko-supply", source_label: "CoinGecko supply", venue: null,
    observed_at: "2026-12-09T10:00:00Z", fetched_at: null, unit: "percent", quote: null, fx_source_id: null,
    fx_observed_at: null },
});

function row(symbol: string, extra: Partial<ScreenEventsRow> = {}): ScreenEventsRow {
  return { coin_id: symbol.toLowerCase(), symbol, unlock_note: "no-unlock-schedule-in-source", next_unlock: null,
    headlines: { exchange: 2, official: null, news: 0, protocol: null, "service-status": 1 }, ...extra };
}

function events(extra: Partial<ScreenEventsResponse> = {}): ScreenEventsResponse {
  return {
    snapshot_gen: 4, index_as_of: "2026-12-10T12:00:00Z", asof: null, start: TIMES[0], end: TIMES[2],
    counted_from: null, headlines_reason: null,
    families: [
      { family: "exchange", sources: ["bybit-announcements"], states: ["ok"], counted: true },
      { family: "official", sources: ["sec-press", "fed-press"], states: ["source-unavailable", "not-collected-yet"], counted: false },
      { family: "news", sources: ["gdelt-crypto"], states: ["stale"], counted: true },
      { family: "protocol", sources: ["github-releases"], states: ["source-unavailable"], counted: false },
      { family: "service-status", sources: ["status-kraken"], states: ["ok"], counted: true },
    ],
    rows: [
      row("SHIB", { next_unlock: { id: "shiba-inu:a", start: "2026-12-20", end: null, prec: "day", size: size(0.25) },
        unlock_note: null }),
      row("PUMP", { next_unlock: { id: "pump-fun:q", start: "2027-01-01", end: "2027-03-31", prec: "quarter",
        size: size(null, "missing") }, unlock_note: null }),
      row("POL", { next_unlock: { id: "pol:m", start: "2026-12-01", end: "2026-12-31", prec: "month", size: size(1.5) },
        unlock_note: null }),
      row("MNT", { unlock_note: "schedule-has-no-upcoming-unlock" }),
      row("QZX", { headlines: null }),
    ],
    generated_at: "2026-12-10T12:30:00Z", sources: [], chart_health: { state: "current", reasons: [] }, ...extra,
  };
}

function tree(screenFetch = () => Promise.resolve(screenData())) {
  return (
    <UniverseProvider fetchData={() => Promise.resolve(universeResponse())}>
      <Suspense fallback={null}>
        <ScreenProvider fetchData={screenFetch}>
          <CoinTable />
        </ScreenProvider>
      </Suspense>
    </UniverseProvider>
  );
}

beforeEach(() => {
  nav.query = "";
  nav.replace.mockReset();
  ev.calls = [];
  ev.answer = null;
});

describe("Screen group 4: events and supply", () => {
  it("is not requested while another group is open (UI spec 5.3)", async () => {
    render(tree());
    await screen.findByTestId("pt-coin-table");
    await act(async () => {});
    expect(ev.calls).toHaveLength(0);
  });

  it("asks once with the anchor, the newest close and tl_asof; a change aborts the old request (P2b2-6)", async () => {
    nav.query = "pt_cols=4&tl_asof=2026-12-08T00:00:00Z";
    const view = render(tree());
    await waitFor(() => expect(ev.calls).toHaveLength(1));
    expect(ev.calls[0].q).toEqual({ start: TIMES[0], end: TIMES[2], asof: "2026-12-08T00:00:00Z" });
    nav.query = "pt_cols=4";
    view.rerender(tree());
    await waitFor(() => expect(ev.calls).toHaveLength(2));
    expect(ev.calls[0].signal?.aborted).toBe(true);
    expect(ev.calls[1].q.asof).toBeNull();
    nav.query = "pt_cols=1";
    view.rerender(tree());
    await act(async () => {});
    expect(ev.calls[1].signal?.aborted).toBe(true);                  // closing the group aborts too
    expect(ev.calls).toHaveLength(2);
  });

  it("counts as served, null counts read their phrase, never 0 (P2b2-7)", async () => {
    nav.query = "pt_cols=4";
    ev.answer = () => Promise.resolve(events());
    render(tree());
    const cell = (k: string, s: string) => screen.getByTestId(`pt-ev-${k}-${s}`).textContent;
    await waitFor(() => expect(cell("exchange", "SHIB")).toBe("2"));
    expect([cell("exchange", "SHIB"), cell("news", "SHIB"), cell("service-status", "SHIB")]).toEqual(["2", "0", "1"]);
    expect(cell("official", "SHIB")).toBe("source unavailable");
    expect(cell("protocol", "SHIB")).toBe("source unavailable");
    expect(cell("exchange", "QZX")).toBe("not retained");
    expect(screen.getByText("Official headlines").closest("th")?.getAttribute("title"))
      .toBe("sec-press: source unavailable · fed-press: not collected yet");
  });

  it("unlock dates follow their precision, the size names its supply date, no countdown word (P2b2-7)", async () => {
    nav.query = "pt_cols=4";
    ev.answer = () => Promise.resolve(events());
    const { container } = render(tree());
    await screen.findByTestId("pt-ev-unlock-SHIB");
    await waitFor(() => expect(screen.getByTestId("pt-ev-unlock-SHIB").textContent).toBe("2026-12-20"));
    expect(screen.getByTestId("pt-ev-unlock-PUMP").textContent).toBe("Q1 2027");
    expect(screen.getByTestId("pt-ev-unlock-POL").textContent).toBe("Dec 2026");
    expect(screen.getByTestId("pt-ev-unlock-MNT").textContent).toBe("the schedule has no upcoming unlock");
    expect(screen.getByTestId("pt-ev-unlock-QZX").textContent).toBe("no unlock schedule in the source");
    expect(screen.getByTestId("pt-ev-size-SHIB").textContent).toBe("0.25 % of circulating, supply of 2026-12-09");
    expect(screen.getByTestId("pt-ev-size-PUMP").textContent).toBe("missing");
    const text = (container.querySelector("table")?.textContent ?? "").toLowerCase();
    for (const w of ["soon", "days left", "in 1", "countdown", "remaining"]) expect(text).not.toContain(w);
  });

  it("a window before the cutoff reads 'since <date>' and names headlines_not_retained", async () => {
    nav.query = "pt_cols=4";
    ev.answer = () => Promise.resolve(events({ counted_from: "2026-09-11T12:00:00Z", headlines_reason: "headlines_not_retained" }));
    render(tree());
    const note = await screen.findByTestId("pt-ev-retention");
    expect(note.textContent).toContain("Headlines before 2026-09-11 12:00 UTC are not retained");
    const head = screen.getByText("Exchange headlines").closest("th")!;
    expect(head.textContent).toContain("since 2026-09-11");
  });

  it("a failed request is one note above the table; its cells read 'not loaded' only (P2b2-10)", async () => {
    nav.query = "pt_cols=4";
    ev.answer = () => Promise.reject(fetchError("http", "/api/pair-trading/screen/events", 500));
    render(tree());
    const note = await screen.findByTestId("pt-ev-error");
    expect(shownText(note)).toContain("Events and supply did not load: the server answered with an error.");
    expect(screen.getAllByTestId("pt-ev-error")).toHaveLength(1);
    expect(screen.getByTestId("pt-ev-exchange-SHIB").textContent).toBe("not loaded");
    const cells = within(screen.getByTestId("pt-coin-table")).getAllByRole("cell").map((td) => td.textContent ?? "");
    expect(cells.filter((t) => /did not load|failed at/.test(t))).toEqual([]);
  });
});
