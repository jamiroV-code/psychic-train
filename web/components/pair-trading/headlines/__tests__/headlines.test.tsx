import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen } from "@testing-library/react";
import { HeadlinesPanel } from "@/components/pair-trading/headlines/HeadlinesLane";
import { CoinStatePhrase } from "@/components/pair-trading/headlines/CoinStatePhrase";
import { REFRESH_CHOICES_S, REFRESH_KEY } from "@/components/pair-trading/headlines/RefreshControl";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import type { HeadlineItem, HeadlinesQuery, HeadlinesResponse } from "@/lib/types/pair-trading/headlines";
import type { SourceStatus } from "@/lib/types/pair-trading/common";

vi.mock("next/navigation", () => ({ usePathname: () => "/pair-trading", useSearchParams: () => new URLSearchParams("") }));

const T = "2026-12-09T10:00:00Z";

function row(source_id: string, family: string, state: SourceStatus["state"] = "ok"): SourceStatus {
  return { source_id, label: source_id, family, state, last_success_at: T, unavailable_since: null, covered: 0,
           total: 0, reason: null };
}

function item(id: string, over: Partial<HeadlineItem> = {}): HeadlineItem {
  return {
    id, lane: "official", publisher_id: "sec-press", publisher_label: "SEC press releases",
    title: `Bearish selling headline ${id}`, summary: null, source_state: null, url: `https://x.example/${id}`,
    published_at: T, first_seen_at: T, coins: [], story_id: id, other_source_count: 0, is_roundup: false,
    event_type: null, scope: "market-wide", scheduled_for: null, starts_at: null, ends_at: null, pair_scope: null,
    ...over,
  };
}

function resp(items: HeadlineItem[], over: Partial<HeadlinesResponse> = {}): HeadlinesResponse {
  return {
    generated_at: T, items, coin: null, coin_state: null, last_collected_at: "2026-12-09T09:55:00Z",
    refresh_default_seconds: 300, hidden_roundups: 0, chart_health: null,
    sources: [row("bybit-announcements", "announcements"), row("sec-press", "official"),
              row("gdelt-crypto", "publisher"), row("rekt-news", "publisher"), row("github-releases", "protocol"),
              row("status-kraken", "service-status"), row("okx-announcements", "announcements", "not-approved")],
    ...over,
  };
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "setTimeout", "clearTimeout", "Date"] });
  vi.setSystemTime(new Date("2026-12-09T12:00:00Z"));
  window.localStorage.clear();
});
afterEach(() => vi.useRealTimers());

describe("HeadlinesPanel refresh (AC-10)", () => {
  it("shows a new item after one interval without reload, and the two times separately", async () => {
    let n = 1;
    const fetchData = vi.fn((q: HeadlinesQuery) =>
      Promise.resolve(resp(Array.from({ length: n }, (_, i) => item(`a${i}`)), { coin: q.coin ?? null })));
    render(<HeadlinesPanel fetchData={fetchData} />);
    await flush();
    expect(screen.getAllByTestId("pt-headline-item")).toHaveLength(1);
    expect(screen.getByTestId("pt-headlines-updated").textContent).toContain("2026-12-09 12:00:00 UTC");
    expect(screen.getByTestId("pt-headlines-collected").textContent).toContain("2026-12-09 09:55 UTC");
    n = 2;
    await act(async () => { vi.advanceTimersByTime(300_000); });
    await flush();
    expect(screen.getAllByTestId("pt-headline-item")).toHaveLength(2);
    expect(screen.getByTestId("pt-headlines-updated").textContent).toContain("12:05:00");
  });

  it("an interval change applies on the next tick and survives a reload (localStorage)", async () => {
    const fetchData = vi.fn(() => Promise.resolve(resp([item("a")])));
    const { unmount } = render(<HeadlinesPanel fetchData={fetchData} />);
    await flush();
    expect(REFRESH_CHOICES_S).toEqual([60, 120, 300, 600, 900]);
    fireEvent.change(screen.getByTestId("pt-headlines-interval"), { target: { value: "60" } });
    expect(window.localStorage.getItem(REFRESH_KEY)).toBe("60");
    const before = fetchData.mock.calls.length;
    await act(async () => { vi.advanceTimersByTime(60_000); });
    await flush();
    expect(fetchData.mock.calls.length).toBe(before + 1);
    unmount();
    render(<HeadlinesPanel fetchData={fetchData} />);
    await flush();
    expect((screen.getByTestId("pt-headlines-interval") as HTMLSelectElement).value).toBe("60");
  });

  it("a stored value outside the choices falls back to the 300 s default", async () => {
    window.localStorage.setItem(REFRESH_KEY, "5");
    render(<HeadlinesPanel fetchData={() => Promise.resolve(resp([]))} />);
    await flush();
    expect((screen.getByTestId("pt-headlines-interval") as HTMLSelectElement).value).toBe("300");
  });

  it("a failed poll keeps the data and shows the failure", async () => {
    let fail = false;
    const fetchData = vi.fn(() => (fail ? Promise.reject(new Error("API request failed -> 500"))
      : Promise.resolve(resp([item("a")]))));
    render(<HeadlinesPanel fetchData={fetchData} />);
    await flush();
    fail = true;
    await act(async () => { vi.advanceTimersByTime(300_000); });
    await flush();
    expect(screen.getAllByTestId("pt-headline-item")).toHaveLength(1);
    expect(screen.getByTestId("pt-headlines-error").textContent).toContain("500");
  });
});

describe("HeadlinesPanel lists", () => {
  it("one named list per approved lane, each with its ChartStatus; lanes never mixed", async () => {
    const items = [item("o1"), item("p1", { lane: "publisher", publisher_label: "news.example via GDELT", scope: "coin" }),
                   item("e1", { lane: "exchange-announcement", event_type: "caution-notice", scope: "coin" })];
    render(<HeadlinesPanel fetchData={() => Promise.resolve(resp(items))} />);
    await flush();
    for (const lane of ["exchange-announcement", "official", "publisher", "protocol", "service-status"]) {
      expect(screen.getByTestId(`pt-headlines-list-${lane}`)).toBeTruthy();
      expect(screen.getByTestId(`pt-headlines-status-${lane}`)).toBeTruthy();
    }
    expect(screen.getByTestId("pt-headlines-list-official").querySelectorAll("[data-testid=pt-headline-item]"))
      .toHaveLength(1);
    expect(screen.getByTestId("pt-headlines-list-exchange-announcement").textContent).toContain("Caution notice");
    expect(screen.getByTestId("pt-headlines-list-official").textContent).toContain("market-wide");
  });

  it("story count, tag rule, outbound full-window link and source text marked", async () => {
    const it1 = item("s1", { lane: "publisher", other_source_count: 2, scope: "coin",
                             coins: [{ coin_id: "shiba-inu", symbol: "SHIB", rule: "cashtag", matched_text: "$SHIB" }] });
    const { container } = render(<HeadlinesPanel fetchData={() => Promise.resolve(resp([it1]))} />);
    await flush();
    const li = screen.getByTestId("pt-headline-item");
    expect(li.textContent).toContain("also reported by 2 other sources");
    expect(li.textContent).toContain("SHIB");
    expect(li.textContent).toContain("cashtag");
    const a = li.querySelector("a")!;
    expect(a.getAttribute("href")).toBe("https://x.example/s1");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.closest("[data-source-text]") ?? a.querySelector("[data-source-text]")).toBeTruthy();
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("hiding round-ups asks the API and names how many are hidden", async () => {
    const fetchData = vi.fn((q: HeadlinesQuery) =>
      Promise.resolve(resp(q.hide_roundups ? [] : [item("r1", { is_roundup: true })],
                           { hidden_roundups: q.hide_roundups ? 1 : 0 })));
    render(<HeadlinesPanel fetchData={fetchData} />);
    await flush();
    fireEvent.click(screen.getByTestId("pt-headlines-hide-roundups"));
    await flush();
    expect(fetchData.mock.calls.at(-1)![0].hide_roundups).toBe(true);
    expect(screen.getByTestId("pt-headlines-hidden").textContent).toContain("1 round-up hidden");
  });

  it("names the attribution once (GDELT link) and adds no CoinGecko line", async () => {
    const { container } = render(<HeadlinesPanel fetchData={() => Promise.resolve(resp([]))} />);
    await flush();
    const attr = screen.getByTestId("pt-headlines-attribution");
    expect(attr.querySelector("a[href='https://www.gdeltproject.org/']")).toBeTruthy();
    expect(attr.textContent).toContain("European Central Bank");
    expect(attr.textContent).toContain("Federal Reserve");
    expect(container.textContent).not.toContain("CoinGecko");
  });
});

describe("my two legs", () => {
  it("filters to the legs and shows each leg's named state where a lane has nothing for it", async () => {
    const fetchData = vi.fn((q: HeadlinesQuery) => {
      if (q.coin === "SHIB" && q.lane === "protocol") {
        return Promise.resolve(resp([], { coin: "SHIB", coin_state: {
          state: "source-unavailable", reason: "source_unavailable", period_start: T, period_end: T,
          healthy_sources: [], unavailable_sources: ["github-releases"] } }));
      }
      if (q.coin) {
        return Promise.resolve(resp([], { coin: q.coin, coin_state: {
          state: "no-headlines-in-period", reason: "", period_start: "2026-12-02T12:00:00Z",
          period_end: "2026-12-09T12:00:00Z", healthy_sources: ["sec-press"], unavailable_sources: [] } }));
      }
      return Promise.resolve(resp([item("l1", { lane: "protocol", pair_scope: "long-leg", scope: "coin" }),
                                   item("u1", { pair_scope: "unrelated" })]));
    });
    render(<HeadlinesPanel fetchData={fetchData} long="PEPE" short="SHIB" />);
    await flush();
    fireEvent.click(screen.getByTestId("pt-headlines-scope-legs"));
    await flush();
    await flush();
    expect(screen.getAllByTestId("pt-headline-item").map((e) => e.textContent)).toEqual([
      expect.stringContaining("l1")]);
    const protocol = screen.getByTestId("pt-headlines-list-protocol");
    const shib = protocol.querySelector("[data-testid=pt-headlines-coin-state][data-coin=SHIB]")!;
    expect(shib.getAttribute("data-state")).toBe("source-unavailable");
    expect(protocol.querySelector("[data-coin=PEPE]")).toBeNull();
  });

  it("the legs choice is off until both legs are chosen", async () => {
    render(<HeadlinesPanel fetchData={() => Promise.resolve(resp([]))} long="PEPE" />);
    await flush();
    expect((screen.getByTestId("pt-headlines-scope-legs") as HTMLInputElement).disabled).toBe(true);
  });
});

describe("CoinStatePhrase", () => {
  const base = { reason: "", period_start: "2026-12-02T12:00:00Z", period_end: "2026-12-09T12:00:00Z",
                 healthy_sources: ["sec-press"], unavailable_sources: ["bls-latest"] };
  it.each([
    ["no-headlines-in-period", "No headlines for SHIB from 2026-12-02 12:00 UTC to 2026-12-09 12:00 UTC"],
    ["cannot-be-collected", "SHIB cannot be collected: no tag rule can name it in a title"],
    ["source-unavailable", "No source of this lane was available for SHIB"],
  ] as const)("%s", (state, phrase) => {
    const { container } = render(<CoinStatePhrase symbol="SHIB" state={{ ...base, state }} />);
    expect(container.textContent).toContain(phrase);
    expect(forbiddenIn(container)).toEqual([]);
  });
});
