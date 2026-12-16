// Bundle B step 1: the coin drawer (UI spec 7.6; D-B-1; UI-19, UI-64). Identity as definition lists with named
// evidence links (no raw URL as visible text), lineage kept, parts closed on open and loaded when first opened, the
// five newest headlines, the readout of the rolling line, `pt_coin` as the open coin.
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { forbiddenIn, identityResponse } from "@/components/pair-trading/__tests__/fixtures";
import { rollingReadout } from "@/components/pair-trading/co-movement/CoMoveBlock";
import { CoinDrawerBody, CoinDrawerHost, useCoinDrawer } from "@/components/pair-trading/coin/CoinDrawer";
import type { CoMoveGridResponse } from "@/lib/types/pair-trading/co-movement";
import type { HeadlineItem, HeadlinesResponse } from "@/lib/types/pair-trading/headlines";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams(nav.query),
  usePathname: () => "/pair-trading",
  useRouter: () => ({ replace: nav.replace, push: vi.fn() }),
}));
const api = vi.hoisted(() => ({ screen: vi.fn(), supply: vi.fn(), grid: vi.fn() }));
vi.mock("@/lib/api/pair-trading/screen", () => ({ fetchScreen: api.screen }));
vi.mock("@/lib/api/pair-trading/supply", () => ({
  fetchSupplyUnlocks: api.supply, fetchSupplyRevisions: api.supply, fetchSupplyEvidence: api.supply,
}));
vi.mock("@/lib/api/pair-trading/co-movement", () => ({ fetchCoMovementGrid: api.grid, fetchCoMovement: vi.fn() }));

const never = () => new Promise<never>(() => undefined);

function headline(i: number): HeadlineItem {
  return {
    id: `h${i}`, lane: "publisher", publisher_id: "gdelt-crypto", publisher_label: "GDELT", title: `Story ${i}`,
    summary: null, source_state: null, url: `https://news.example.test/${i}`, published_at: `2026-12-0${i}T08:00:00Z`,
    first_seen_at: `2026-12-0${i}T08:05:00Z`, coins: [], story_id: `s${i}`, other_source_count: 0, is_roundup: false,
    event_type: null, scope: "coin", scheduled_for: null, starts_at: null, ends_at: null, pair_scope: null,
  } as HeadlineItem;
}

function headlines(n: number): HeadlinesResponse {
  return { generated_at: "2026-12-10T00:00:00Z", sources: [], items: Array.from({ length: n }, (_, i) => headline(9 - i)),
           coin: "POL", coin_state: null, last_collected_at: null, refresh_default_seconds: 300, hidden_roundups: 0,
           chart_health: null } as HeadlinesResponse;
}

function body(over: Partial<Parameters<typeof CoinDrawerBody>[0]> = {}) {
  return render(<CoinDrawerBody symbol="POL" fetchIdentityData={() => Promise.resolve(identityResponse())}
                                fetchHeadlineData={() => Promise.resolve(headlines(7))} {...over} />);
}

beforeEach(() => {
  nav.query = "";
  nav.replace.mockReset();
  api.screen.mockReset().mockImplementation(never);
  api.supply.mockReset().mockImplementation(never);
  api.grid.mockReset().mockImplementation(never);
});

describe("CoinDrawer", () => {
  it("identity: one definition list per registry row, the listing basis, lineage; no forbidden word", async () => {
    const { container } = body();
    const rows = await screen.findByTestId("pt-coin-detail-markets");
    expect(rows.querySelectorAll("dl")).toHaveLength(identityResponse().markets.length);
    expect(rows.querySelector("table")).toBeNull();
    expect(rows.textContent).toContain("fixture notice · venue announcement · checked 2026-11-17");
    expect(rows.textContent).toContain("2024-09-13T10:00:00Z (venue-announcement)");
    expect(rows.textContent).toContain("basis unknown");
    expect(screen.getByTestId("pt-coin-detail-row-0").textContent).toContain("POLUSDT");
    const legacy = screen.getByTestId("pt-coin-detail-row-1").textContent ?? "";
    expect(legacy).toContain("withheld until verified");
    expect(legacy).not.toContain("MATICUSDT");
    const unverified = screen.getByTestId("pt-coin-detail-row-2").textContent ?? "";
    expect(unverified).toContain("not verified");
    expect(unverified).toContain("multiplier read from base-asset spelling; needs announcement");
    expect(screen.getByTestId("pt-coin-detail-lineage").textContent).toContain("Renamed from MATIC on 2024-09-10");
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("evidence with a URL is a link named by host, method and date; the URL is never visible text; Copy copies it", async () => {
    const data = identityResponse();
    data.markets[0].evidence = { method: "venue-announcement", ref: "https://www.binance.com/en/support/announcement/x1",
                                 checked_at: "2026-12-01" };
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    body({ fetchIdentityData: () => Promise.resolve(data) });
    const row = await screen.findByTestId("pt-coin-detail-row-0");
    const link = within(row).getByRole("link");
    expect(link.textContent).toBe("binance.com · venue announcement · checked 2026-12-01");
    expect(link.getAttribute("href")).toBe(data.markets[0].evidence.ref);
    expect(screen.getByTestId("pt-coin-drawer-body").textContent).not.toContain("https://");
    fireEvent.click(within(row).getByRole("button", { name: /copy the evidence link/i }));
    expect(writeText).toHaveBeenCalledWith(data.markets[0].evidence.ref);
  });

  it("every part after the price is a closed disclosure; co-movement, supply and headlines load when opened", async () => {
    body();
    const parts = ["identity", "venues", "comove", "supply", "news"].map((p) => screen.getByTestId(`pt-coin-drawer-${p}`));
    expect(parts.every((d) => !(d as HTMLDetailsElement).open)).toBe(true);
    expect(api.grid).not.toHaveBeenCalled();
    expect(api.supply).not.toHaveBeenCalled();
    expect(screen.queryByTestId("pt-coin-drawer-headlines")).toBeNull();
    const open = (id: string) => {
      const d = screen.getByTestId(id) as HTMLDetailsElement;
      d.open = true;
      fireEvent(d, new Event("toggle"));
    };
    open("pt-coin-drawer-comove");
    await waitFor(() => expect(api.grid).toHaveBeenCalledWith("POL"));
    open("pt-coin-drawer-supply");
    await waitFor(() => expect(api.supply).toHaveBeenCalled());
    open("pt-coin-drawer-news");
    const news = await screen.findByTestId("pt-coin-drawer-headlines");
    expect([...news.querySelectorAll("li a")].map((a) => a.textContent)).toEqual(
      ["Story 9", "Story 8", "Story 7", "Story 6", "Story 5"]);                     // the five newest, as served
  });

  it("the header sets either leg and links to the timetable with the coin", async () => {
    nav.query = "long=SHIB&short=POL&tf=4h";
    body();
    fireEvent.click(screen.getByTestId("pt-coin-drawer-long"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=POL&tf=4h", { scroll: false });
    expect(screen.getByTestId("pt-coin-drawer-timeline").getAttribute("href")).toBe("/pair-trading/timeline?long=POL&tf=4h");
  });

  it("the price line comes from the Screen answer with the anchor, interval and mode, no narrative filter", async () => {
    nav.query = "anchor=week&tf=4h&narr=layer-2";
    body();
    await waitFor(() => expect(api.screen).toHaveBeenCalled());
    expect(api.screen.mock.calls[0][0]).toEqual({ anchor: "week", tf: "4h", mode: "usd", narr: [] });
  });

  it("a coin with no rows says no market data source; a redenomination without ratio says so", async () => {
    const data = identityResponse();
    data.markets = [];
    data.lineage = [{ prior_symbol: "MKR", change: "redenomination", ratio: null, effective_date: null,
                      evidence: { method: null, ref: "fixture", checked_at: null } }];
    body({ symbol: "SKY", fetchIdentityData: () => Promise.resolve(data) });
    expect((await screen.findByTestId("pt-coin-detail-no-rows")).textContent).toContain("no market data source");
    expect(screen.getByTestId("pt-coin-detail-lineage").textContent).toContain(
      "ratio not recorded, earlier history is identity unverified");
  });
});

describe("useCoinDrawer and the host", () => {
  function Opener() {
    const d = useCoinDrawer();
    return <button type="button" onClick={() => d.open("POL")}>open</button>;
  }

  it("opening writes pt_coin and keeps every other key; the host opens on pt_coin; Close removes it", async () => {
    nav.query = "long=SHIB&pt_cols=2";
    const { unmount } = render(<Opener />);
    fireEvent.click(screen.getByText("open"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=SHIB&pt_cols=2&pt_coin=POL", { scroll: false });
    unmount();
    nav.query = "long=SHIB&pt_cols=2&pt_coin=POL";
    render(<CoinDrawerHost fetchIdentityData={() => Promise.resolve(identityResponse())} />);
    expect(await screen.findByTestId("pt-coin-drawer")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("pt-coin-drawer-close"));
    await waitFor(() => expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=SHIB&pt_cols=2", { scroll: false }));
  });
});

describe("co-movement readout", () => {
  const grid = { corr_btc_history: [0.31, null, 0.555], history_times: ["2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z",
                 "2026-12-03T00:00:00Z"] } as unknown as CoMoveGridResponse;

  it("prints the exact served r under the pointer, or its phrase", () => {
    expect(rollingReadout(grid, 0, 240)).toEqual({ day: "2026-12-01", r: "0.31" });
    expect(rollingReadout(grid, 120, 240)).toEqual({ day: "2026-12-02", r: "no value" });
    expect(rollingReadout(grid, 240, 240).r).toBe("0.56");
    expect(rollingReadout(grid, null, 240)).toEqual({ day: "point at the line", r: "" });
  });
});
