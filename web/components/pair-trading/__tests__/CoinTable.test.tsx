import { beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { Suspense } from "react";
import { CoinTable } from "@/components/pair-trading/coins/CoinTable";
import { UniverseProvider } from "@/components/pair-trading/coins/UniverseProvider";
import { SelectionBar } from "@/components/pair-trading/SelectionBar";
import { fetchError, forbiddenIn, identityResponse, shownText, universeResponse } from "@/components/pair-trading/__tests__/fixtures";
import type { UniverseResponse } from "@/lib/types/pair-trading/universe";

const nav = vi.hoisted(() => ({ query: "", replace: vi.fn() }));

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
vi.mock("@/lib/api/pair-trading/screen", () => ({ fetchScreen: () => new Promise(() => undefined) }));

function renderWith(fetchData: () => Promise<UniverseResponse>) {
  return render(
    <UniverseProvider fetchData={fetchData}>
      <Suspense fallback={null}>
        <SelectionBar />
        <CoinTable />
      </Suspense>
    </UniverseProvider>,
  );
}

beforeEach(() => {
  nav.query = "";
  nav.replace.mockReset();
});

describe("CoinTable", () => {
  it("lists every coin with counts and coverage", async () => {
    nav.query = "pt_cols=3";                                   // PT-UI-2b2: venue cells live in group 3
    renderWith(() => Promise.resolve(universeResponse()));
    const table = await screen.findByTestId("pt-coin-table");
    expect(within(table).getAllByTestId(/^pt-coin-row-/).map((r) => r.dataset.testid)).toEqual([
      "pt-coin-row-SHIB", "pt-coin-row-PUMP", "pt-coin-row-POL", "pt-coin-row-MNT", "pt-coin-row-QZX"]);
    expect(screen.getByTestId("pt-shown-counts").textContent).toBe("Showing 5, hidden 0, total 5");
    const lines = within(screen.getByTestId("pt-coverage")).getAllByRole("listitem").map((li) => li.textContent);
    expect(lines[0]).toMatch(/^Binance USD-M: 0 verified · \d+ unverified · \d+ without a row$/);   // UI-63: one per venue
    expect(lines).toHaveLength(universeResponse().coverage_by_source.length);
    expect(screen.getByText("Market-value position")).toBeInTheDocument();
  });

  it("the leg buttons read Long and Short, name the coin and keep aria-pressed (UI-63)", async () => {
    nav.query = "long=SHIB";
    renderWith(() => Promise.resolve(universeResponse()));
    const long = await screen.findByTestId("pt-choose-long-SHIB");
    const short = screen.getByTestId("pt-choose-short-SHIB");
    expect([long.textContent, short.textContent]).toEqual(["Long", "Short"]);
    expect(long).toHaveAccessibleName("Set SHIB as the long leg");
    expect(short).toHaveAccessibleName("Set SHIB as the short leg");
    expect(long).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Set PUMP as the short leg" })).toHaveAttribute("aria-pressed", "false");
  });

  it("verified cell shows the market name, quote and unit factor", async () => {
    nav.query = "pt_cols=3";
    renderWith(() => Promise.resolve(universeResponse()));
    const cell = await screen.findByTestId("pt-cell-SHIB-binance-usdm");
    expect(cell.dataset.state).toBe("ok");
    expect(cell.textContent).toContain("1000SHIBUSDT");
    expect(cell.textContent).toContain("USDT");
    expect(screen.getByTestId("pt-unit-factor-SHIB-binance-usdm").textContent).toContain("unit factor 1000");
    expect(screen.getByTestId("pt-price-source-SHIB").textContent).toBe("Binance USD-M 1000SHIBUSDT");
  });

  it("unverified cell shows the phrase and no market name", async () => {
    nav.query = "pt_cols=3";
    renderWith(() => Promise.resolve(universeResponse()));
    const cell = await screen.findByTestId("pt-cell-PUMP-binance-usdm");
    expect(cell.textContent).toBe("identity unverified");
  });

  it("legacy cell is marked and the renamed coin is one row with the marker", async () => {
    nav.query = "pt_cols=3";
    renderWith(() => Promise.resolve(universeResponse()));
    expect((await screen.findByTestId("pt-cell-POL-binance-spot")).textContent).toBe(
      "legacy market, identity unverified");
    expect(screen.getByTestId("pt-rename-POL").textContent).toBe("renamed from MATIC");
    expect(screen.getAllByTestId(/^pt-coin-row-POL$/)).toHaveLength(1);
  });

  it("no-market coin reads no market data source; unapproved source reads source not approved", async () => {
    nav.query = "pt_cols=3";
    renderWith(() => Promise.resolve(universeResponse()));
    expect((await screen.findByTestId("pt-price-source-QZX")).textContent).toBe("no market data source");
    expect(screen.getByTestId("pt-cell-QZX-binance-usdm").textContent).toBe("no market data source");
    expect(screen.getByTestId("pt-cell-QZX-hyperliquid-perp").textContent).toBe("source not approved");
    expect(screen.getByTestId("pt-detail-QZX").getAttribute("title")).toBeNull();   // the name is the title (missing)
  });

  it("filters by narrative and lists Unassigned coins as a group", async () => {
    nav.query = "narr=unassigned";
    renderWith(() => Promise.resolve(universeResponse()));
    await screen.findByTestId("pt-coin-table");
    expect(screen.getAllByTestId(/^pt-coin-row-/).map((r) => r.dataset.testid)).toEqual(["pt-coin-row-QZX"]);
    expect(screen.getByTestId("pt-shown-counts").textContent).toBe("Showing 1, hidden 4, total 5");
    expect(screen.getByTestId("pt-narr-unassigned").textContent).toBe("Unassigned (1)");
    fireEvent.click(screen.getByTestId("pt-narr-layer-2"));
    expect(nav.replace).toHaveBeenCalledWith("/pair-trading?narr=unassigned,layer-2", { scroll: false });
  });

  it("narratives unavailable is stated, not hidden", async () => {
    const data = universeResponse();
    data.narratives_as_of = { value: null, state: "source-unavailable", reason: "narratives file could not be read",
                              prov: null, unavailable_since: null };
    data.narratives = [];
    data.coins = data.coins.map((c) => ({ ...c, narratives: [], unassigned: false }));
    renderWith(() => Promise.resolve(data));
    expect((await screen.findByTestId("pt-narratives-unavailable")).textContent).toContain("source unavailable");
    expect(screen.queryByTestId("pt-narr-unassigned")).toBeNull();
    expect(within(screen.getByTestId("pt-coin-row-SHIB")).getByText("narratives unavailable")).toBeInTheDocument();
  });

  it("a failed narratives or list source keeps its last values, read source unavailable since <date>", async () => {
    const data = universeResponse();
    const since = "2026-11-16T20:00:00Z";
    data.narratives_as_of = { ...data.narratives_as_of, state: "source-unavailable", unavailable_since: since };
    data.coins = data.coins.map((c) => ({ ...c, name: { ...c.name, state: "source-unavailable", unavailable_since: since } }));
    renderWith(() => Promise.resolve(data));
    expect((await screen.findByTestId("pt-narratives-since")).textContent).toBe(
      "(source unavailable since 2026-11-16 20:00 UTC)");
    expect(screen.getByTestId("pt-narr-unassigned")).toBeInTheDocument();
    expect(screen.queryByTestId("pt-narratives-unavailable")).toBeNull();
    expect(screen.getByTestId("pt-detail-SHIB").getAttribute("title")).toBe(        // PT-UI-2b2: the name is the title
      "SHIB (source unavailable since 2026-11-16 20:00 UTC)");
  });

  it("an API error keeps the last data with a dated plain-language note (UI-55)", async () => {
    const fetchData = vi.fn().mockResolvedValueOnce(universeResponse()).mockRejectedValueOnce(
      fetchError("http", "/api/pair-trading/universe", 503));
    renderWith(fetchData);
    await screen.findByTestId("pt-coin-table");
    await act(async () => {
      fireEvent.click(screen.getByText("Reload list"));
    });
    const note = await screen.findByTestId("pt-api-error");
    const shown = shownText(note);
    expect(shown).toMatch(/The coin list did not load: the server answered with an error\. \(\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC\)/);
    expect(shown).toContain("Showing the data loaded at 2026-11-17 06:00 UTC.");
    for (const bad of ["API request", "ms:", "/api/"]) expect(shown).not.toContain(bad);
    expect(note.querySelector("details")?.textContent).toContain("503");
    expect(screen.getByTestId("pt-coin-row-SHIB")).toBeInTheDocument();
  });

  it("a hidden or unknown narrative id in the URL is ignored with a note, not an empty list", async () => {
    nav.query = "narr=privacy,memecoins";
    renderWith(() => Promise.resolve(universeResponse()));
    await screen.findByTestId("pt-coin-table");
    expect(screen.getByTestId("pt-shown-counts").textContent).toBe("Showing 2, hidden 3, total 5");
    expect(screen.getAllByTestId("pt-narr-note").map((n) => n.textContent)).toEqual([
      'Narrative "privacy" is not in the list and was ignored.']);
    expect(screen.getByTestId("pt-narr-memecoins")).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByTestId("pt-narr-memecoins"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading", { scroll: false });
  });

  it("with narratives unavailable every narrative filter is ignored with a note", async () => {
    nav.query = "narr=memecoins,unassigned";
    const data = universeResponse();
    data.narratives_as_of = { value: null, state: "source-unavailable", reason: "narratives file could not be read",
                              prov: null, unavailable_since: null };
    data.narratives = [];
    data.coins = data.coins.map((c) => ({ ...c, narratives: [], unassigned: false }));
    renderWith(() => Promise.resolve(data));
    await screen.findByTestId("pt-coin-table");
    expect(screen.getByTestId("pt-shown-counts").textContent).toBe("Showing 5, hidden 0, total 5");
    expect(screen.getAllByTestId("pt-narr-note").map((n) => n.textContent)).toEqual([
      'Narrative filter "memecoins" was ignored: narratives unavailable.',
      'Narrative filter "unassigned" was ignored: narratives unavailable.']);
  });

  it("first load failing shows the error and no table", async () => {
    renderWith(() => Promise.reject(fetchError("timeout", "/api/pair-trading/universe")));
    expect(shownText(await screen.findByTestId("pt-api-error"))).toContain(
      "The coin list did not load: the server did not answer within 10 s.");
    expect(screen.queryByTestId("pt-coin-table")).toBeNull();
  });

  it("Retry on a failed first load fetches once more and shows the list", async () => {
    const fetchData = vi.fn()
      .mockRejectedValueOnce(fetchError("timeout", "/api/pair-trading/universe"))
      .mockResolvedValue(universeResponse());
    renderWith(fetchData);
    const note = await screen.findByTestId("pt-api-error");
    expect(fetchData).toHaveBeenCalledTimes(1);
    await act(async () => {
      fireEvent.click(note.querySelector("button")!);
    });
    await screen.findByTestId("pt-coin-table");
    expect(fetchData).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId("pt-api-error")).toBeNull();
  });

  it("choosing legs writes the URL; the bar shows the chosen legs and drops unknown ones", async () => {
    nav.query = "long=SHIB&short=DOGE";
    renderWith(() => Promise.resolve(universeResponse()));
    await screen.findByTestId("pt-coin-table");
    expect(screen.getByTestId("pt-long-leg").textContent).toContain("Long leg: SHIB");
    expect(screen.getByTestId("pt-short-leg").textContent).toContain("Short leg: none chosen");
    expect(screen.getByTestId("pt-selection-note").textContent).toBe(
      "Short leg DOGE is not in the list and was dropped.");
    fireEvent.click(screen.getByTestId("pt-choose-short-PUMP"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=SHIB&short=PUMP", { scroll: false });
    fireEvent.click(screen.getByTestId("pt-choose-short-SHIB"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?short=SHIB", { scroll: false });
  });

  it("two leg clicks in one tick keep both legs: the second write starts from the first (Bundle B D-B-3)", async () => {
    nav.query = "pt_cols=2";
    renderWith(() => Promise.resolve(universeResponse()));
    await screen.findByTestId("pt-coin-table");
    fireEvent.click(screen.getByTestId("pt-choose-long-SHIB"));
    fireEvent.click(screen.getByTestId("pt-choose-short-PUMP"));           // before the URL of the first renders
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=SHIB&short=PUMP&pt_cols=2", { scroll: false });
    fireEvent.click(screen.getByTestId("pt-choose-long-PUMP"));             // the same coin moves, the other clears
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?long=PUMP&pt_cols=2", { scroll: false });
  });

  it("a coin name opens the drawer through pt_coin; the drawer shows the identity rows (Bundle B D-B-1)", async () => {
    renderWith(() => Promise.resolve(universeResponse()));
    fireEvent.click(await screen.findByTestId("pt-detail-POL"));
    expect(nav.replace).toHaveBeenLastCalledWith("/pair-trading?pt_coin=POL", { scroll: false });
    cleanup();
    nav.query = "pt_coin=POL";
    renderWith(() => Promise.resolve(universeResponse()));
    const drawer = await screen.findByTestId("pt-coin-detail-markets", {}, { timeout: 3000 });
    expect(drawer.textContent).toContain("POLUSDT");
    expect(screen.getByTestId("pt-coin-detail-lineage").textContent).toContain("Renamed from MATIC on 2024-09-10");
  });

  it("rendered copy contains no forbidden word", async () => {
    nav.query = "pt_coin=POL";
    renderWith(() => Promise.resolve(universeResponse()));
    await screen.findByTestId("pt-coin-detail-markets", {}, { timeout: 3000 });
    expect(forbiddenIn(document.body)).toEqual([]);
  });

  it("the copy check goes red on a planted word and ignores data-source-text", () => {
    const el = document.createElement("div");
    el.innerHTML = "<p>Top pick</p><span data-source-text>bullish headline</span>";
    expect(forbiddenIn(el)).toEqual(["pick"]);
  });
});
