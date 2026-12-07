import { describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";

import { ChainPanel } from "@/components/onchain/ChainPanel";
import { OnchainDashboard } from "@/components/onchain/OnchainDashboard";
import * as islandLoader from "@/lib/island-loader";
import { buildPanelModel } from "@/lib/onchain-view-model";
import { isoDateToUtcSeconds } from "@/lib/regime-chart-sync";
import type { OnchainGrowthResponse, OnchainMetric } from "@/lib/types/onchain";
import { ATTRIBUTION, GRID, allUnavailableResponse, makeResponse } from "./fixtures";

/**
 * The plots are Svelte/LayerChart islands (ADR-1) that jsdom does not mount,
 * so what was asserted against a mocked lightweight-charts instance is now
 * asserted on the model that feeds them and on the DOM the panel still owns.
 */

const LIVE = ["ethereum", "base", "arbitrum", "optimism", "polygon", "robinhood"];

function fetcher(make: (m: OnchainMetric, s?: string) => OnchainGrowthResponse = (m, s) => makeResponse(m, s)) {
  return vi.fn((m: OnchainMetric, s?: string) => Promise.resolve(make(m, s)));
}

async function renderLoaded(fetchData = fetcher()) {
  render(<OnchainDashboard fetchData={fetchData} />);
  await screen.findByTestId("onchain-dashboard");
  return fetchData;
}

describe("OnchainDashboard", () => {
  it("shows loading, then 6 live panels and 3 unavailable cards with no zero", async () => {
    render(<OnchainDashboard fetchData={fetcher()} />);
    expect(screen.getByTestId("onchain-loading")).toBeInTheDocument();
    await screen.findByTestId("onchain-dashboard");
    for (const id of LIVE) expect(screen.getByTestId(`onchain-panel-${id}`)).toBeInTheDocument();
    for (const id of ["solana", "bnb", "tron"]) {
      const card = screen.getByTestId(`onchain-unavailable-${id}`);
      expect(card).toHaveTextContent("Source unavailable");
      expect(card.textContent).not.toMatch(/\b0\b/);
      expect(screen.queryByTestId(`onchain-panel-${id}`)).toBeNull();
    }
  });

  it("first load uses the API default range; metric and range changes re-fetch with ?start=", async () => {
    const f = await renderLoaded();
    expect(f).toHaveBeenLastCalledWith("active_addresses", undefined);

    await act(async () => fireEvent.click(screen.getByTestId("onchain-metric-transactions")));
    await waitFor(() => expect(screen.getByTestId("onchain-dashboard")).toHaveAttribute("data-metric", "transactions"));
    expect(f).toHaveBeenLastCalledWith("transactions", "2025-09-20"); // last grid date - 365 days

    await act(async () => fireEvent.click(screen.getByTestId("onchain-range-2y")));
    expect(f).toHaveBeenLastCalledWith("transactions", "2024-09-20");
    await act(async () => fireEvent.click(screen.getByTestId("onchain-range-all")));
    expect(f).toHaveBeenLastCalledWith("transactions", GRID[0]);
    expect(screen.getByTestId("onchain-range-all")).toHaveAttribute("aria-checked", "true");
  });

  it("keeps the previous render dimmed while re-fetching", async () => {
    let resolve: (r: OnchainGrowthResponse) => void = () => {};
    const f = vi.fn((m: OnchainMetric, s?: string) =>
      f.mock.calls.length === 1 ? Promise.resolve(makeResponse(m, s)) : new Promise<OnchainGrowthResponse>((r) => (resolve = r))
    );
    await renderLoaded(f);
    await act(async () => fireEvent.click(screen.getByTestId("onchain-range-5y")));
    expect(screen.getByTestId("onchain-refetching")).toBeInTheDocument();
    expect(screen.getByTestId("onchain-panel-ethereum")).toBeInTheDocument();
    await act(async () => resolve(makeResponse("active_addresses", "2021-09-21")));
    expect(screen.queryByTestId("onchain-refetching")).toBeNull();
  });

  it("shows shared provenance once, collapsible method drawer, and zero per-card source duplication (AC-12)", async () => {
    await renderLoaded();
    const shared = screen.getByTestId("onchain-shared-provenance");
    expect(shared).toBeVisible();
    expect(shared).toHaveTextContent("Source: growthepie");
    expect(shared).toHaveTextContent("unique addresses active per UTC day");
    expect(screen.queryByTestId(/^onchain-panel-.*-source$/)).toBeNull();
    expect(screen.getByTestId("onchain-provenance-drawer")).toBeInTheDocument();
    expect(screen.getByTestId("onchain-method-note")).toHaveTextContent("180-day low");
  });

  it("renders strictly 4 permanent direct-child wrappers inside every live ChainPanel for CSS subgrid", async () => {
    await renderLoaded();
    for (const id of LIVE) {
      const card = screen.getByTestId(`onchain-panel-${id}`);
      expect(card.children).toHaveLength(4);
    }
  });

  it("displays true Peak chip and supports global & per-panel Raw and Log/Linear toggles via in-place island .update()", async () => {
    const panelUpdates: unknown[] = [];
    const panelMounts = vi.fn(() => Object.assign(() => {}, { update: (next: unknown) => panelUpdates.push(next) }));
    const overlayMounts = vi.fn(() => Object.assign(() => {}, { update: () => {} }));
    let capturedOnHover: ((idx: number | null) => void) | undefined;
    const spy = vi.spyOn(islandLoader, "loadIslands").mockResolvedValue({
      mountSpreadChart: () => () => {},
      createHoverSync: ({ onHover }) => {
        capturedOnHover = onHover;
        return { state: { hoverIndex: null }, setHover: (i) => onHover?.(i) };
      },
      createPanelSync: () => ({
        state: { from: 0, to: GRID.length - 1, hoverIndex: null },
        registerElement: () => () => {},
        zoomAt: () => {},
        setHover: (i) => capturedOnHover?.(i),
        visibleBounds: () => ({ lo: 0, hi: GRID.length - 1 }),
      }),
      mountNarrativePanel: () => () => {},
      mountOnchainPanel: panelMounts,
      mountOnchainOverlay: overlayMounts,
      mountSimpleLines: () => () => {},
      mountPerpPane: () => () => {},
      mountRegimePanel: () => () => {},
    });

    try {
      await renderLoaded();
      await waitFor(() => expect(panelMounts).toHaveBeenCalledTimes(6));
      expect(screen.getByTestId("onchain-panel-ethereum-peak")).toHaveTextContent("Peak 1,500 on 2026-09-20");
      expect(screen.getByTestId("onchain-panel-ethereum")).toHaveAttribute("data-show-raw", "false");
      expect(screen.getByTestId("onchain-panel-ethereum")).toHaveAttribute("data-scale", "linear");

      const mountsBefore = panelMounts.mock.calls.length;
      const updatesBefore = panelUpdates.length;
      await act(async () => fireEvent.click(screen.getByTestId("onchain-global-raw-toggle")));
      for (const id of LIVE) {
        expect(screen.getByTestId(`onchain-panel-${id}`)).toHaveAttribute("data-show-raw", "true");
      }
      await act(async () => fireEvent.click(screen.getByTestId("onchain-panel-ethereum-scale-log")));
      expect(screen.getByTestId("onchain-panel-ethereum")).toHaveAttribute("data-scale", "log");
      expect(panelMounts).toHaveBeenCalledTimes(mountsBefore);
      expect(panelUpdates.length).toBeGreaterThan(updatesBefore);

      // rAF-coalesced hover update reaches panel readouts
      await act(async () => {
        capturedOnHover?.(3);
        await new Promise((r) => setTimeout(r, 30));
      });
      expect(screen.getByTestId("onchain-panel-arbitrum-readout")).toHaveTextContent(`on ${GRID[3]}`);
    } finally {
      spy.mockRestore();
    }
  });

  it("renders the growthepie attribution once, verbatim, with a link (E6)", async () => {
    await renderLoaded();
    const footers = screen.getAllByTestId("onchain-attribution");
    expect(footers).toHaveLength(1);
    expect(screen.getByTestId("onchain-attribution-text").textContent).toBe(ATTRIBUTION);
    expect(within(footers[0]).getByRole("link")).toHaveAttribute("href", "https://www.growthepie.com");
  });

  it("omits the attribution footer and shows the empty state when no chain is live", async () => {
    render(<OnchainDashboard fetchData={fetcher(() => allUnavailableResponse())} />);
    await screen.findByTestId("onchain-empty");
    expect(screen.queryByTestId("onchain-attribution")).toBeNull();
    expect(screen.queryByTestId("onchain-comparison")).toBeNull();
    expect(screen.getByTestId("onchain-unavailable-solana")).toBeInTheDocument();
  });

  it("shows Robinhood's limited-history copy with the API gate date", async () => {
    await renderLoaded();
    expect(screen.getByTestId("onchain-panel-robinhood-limited-history")).toHaveTextContent(
      "Limited history — floor/ramp markers from 2027-01-10"
    );
    expect(screen.queryByTestId("onchain-panel-ethereum-limited-history")).toBeNull();
  });

  it("maps every floor/ramp state; 'Near floor' only for state=floor", async () => {
    await renderLoaded();
    const expected: Record<string, string> = {
      ethereum: "Neutral",
      base: "Ramping",
      arbitrum: "Declining",
      optimism: "Neutral",
      polygon: "Near floor",
      robinhood: "Not enough history",
    };
    for (const [id, text] of Object.entries(expected)) {
      expect(screen.getByTestId(`onchain-panel-${id}-state`)).toHaveTextContent(text);
    }
    expect(screen.getAllByText("Near floor")).toHaveLength(1);
    expect(screen.getByTestId("onchain-panel-polygon-state")).toHaveAttribute("data-state", "floor");
  });

  it("shows stale badges and banner, and the redistribution badge only when not redistributable", async () => {
    await renderLoaded(fetcher((m, s) => makeResponse("transactions", s)));
    expect(screen.getByTestId("onchain-panel-base-stale")).toHaveTextContent("5 days ago");
    expect(screen.getByTestId("onchain-stale-banner")).toHaveTextContent("Base last updated 5 days ago");
    expect(screen.queryByTestId("onchain-panel-ethereum-stale")).toBeNull();
    expect(screen.queryByTestId("onchain-panel-ethereum-redistribution")).toBeNull();
    expect(screen.getByTestId("onchain-panel-base-crosscheck-redistribution")).toHaveAttribute("data-redistributable", "false");
  });

  it("renders the L2BEAT cross-check as display-only text, only when present", async () => {
    await renderLoaded(fetcher((m, s) => makeResponse("transactions", s)));
    const note = screen.getByTestId("onchain-panel-base-crosscheck");
    expect(note).toHaveTextContent("display only");
    expect(note).toHaveTextContent("-0.05%");
    expect(screen.queryByTestId("onchain-panel-ethereum-crosscheck")).toBeNull();
  });

  it("shades pre-launch points, draws markers from the API, and breaks lines at gap_before", async () => {
    await renderLoaded();
    expect(screen.getByTestId("onchain-panel-polygon-prelaunch")).toHaveTextContent("before launch (2025-09-22)");
    expect(screen.queryByTestId("onchain-panel-ethereum-prelaunch")).toBeNull();
    // Markers come from the API verbatim, in order, and are counted on the DOM.
    const eth = makeResponse("active_addresses").chains.find((c) => c.id === "ethereum")!;
    expect(buildPanelModel(eth, GRID).markers).toEqual([
      expect.objectContaining({ date: GRID[1], kind: "floor" }),
      expect.objectContaining({ date: GRID[4], kind: "ramp" }),
    ]);
    expect(screen.getByTestId("onchain-chart-ethereum")).toHaveAttribute("data-marker-count", "2");
    expect(screen.getByTestId("onchain-chart-ethereum")).toHaveAttribute("data-gap-dates", "2025-09-25");
  });

  it("gives every live chain exactly one plot host, and no more", async () => {
    await renderLoaded();
    // One host per live chain. The plots themselves are islands and are not
    // mounted under jsdom; that they draw and stay in sync is covered by
    // e2e/onchain.spec.ts in a real browser.
    expect(screen.getAllByTestId(/^onchain-chart-/)).toHaveLength(6);
  });

  it("moves a panel readout to the hovered date rather than the latest", () => {
    // Hover arrives as a prop, so it is asserted directly on the panel instead
    // of by firing a crosshair at a mocked chart.
    const chain = makeResponse("active_addresses").chains.find((c) => c.id === "arbitrum")!;
    const model = buildPanelModel(chain, GRID);
    const panel = (hoverIndex: number | null) => (
      <ChainPanel
        chain={chain}
        model={model}
        gridDates={GRID}
        gridTimes={GRID.map(isoDateToUtcSeconds)}
        generatedUtc="2026-09-29T00:00:00Z"
        sync={null}
        hoverIndex={hoverIndex}
      />
    );
    const { rerender } = render(panel(4));
    expect(screen.getByTestId("onchain-panel-arbitrum-readout")).toHaveTextContent("1,400 on 2026-09-19");
    // With nothing hovered it falls back to the latest date that has a value.
    rerender(panel(null));
    expect(screen.getByTestId("onchain-panel-arbitrum-readout")).not.toHaveTextContent("on 2026-09-19");
  });

  it("shows an error with retry when the first load fails", async () => {
    const f = vi
      .fn<(m: OnchainMetric, s?: string) => Promise<OnchainGrowthResponse>>()
      .mockRejectedValueOnce(new Error("boom"))
      .mockImplementation((m, s) => Promise.resolve(makeResponse(m, s)));
    render(<OnchainDashboard fetchData={f} />);
    expect(await screen.findByTestId("onchain-error")).toHaveTextContent("boom");
    await act(async () => fireEvent.click(screen.getByTestId("onchain-retry")));
    await screen.findByTestId("onchain-dashboard");
  });
});
