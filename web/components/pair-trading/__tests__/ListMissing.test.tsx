// Phase 09 R-6: with the coin list itself missing the API answers 200 in each route's shape with a named state
// (`list-missing.json` is the API's own output for that case, arrays shortened). The Pair and Timeline views render
// it without crashing and name the state.
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { Suspense } from "react";
import { LegEvidencePanel } from "@/components/pair-trading/evidence/LegEvidencePanel";
import { PairView, type PairFetchers } from "@/components/pair-trading/pair/PairView";
import { TimelineSection } from "@/components/pair-trading/timeline/TimelineSection";
import type { PairActivityResponse, PairContextResponse, PairResponse } from "@/lib/types/pair-trading/pair";
import type { EvidenceResponse, TimelineResponse } from "@/lib/types/pair-trading/timeline";
import missing from "./list-missing.json";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("long=SHIB&short=PEPE"),
  usePathname: () => "/pair-trading/pair",
  useRouter: () => ({ replace: vi.fn() }),
}));
vi.mock("@/components/pair-trading/coins/UniverseProvider", () => ({ useUniverse: () => ({ symbols: undefined }) }));
vi.mock("@/lib/island-loader", () => ({ loadIslands: () => Promise.reject(new Error("no islands in tests")) }));

const data = missing as unknown as {
  pair: PairResponse; activity: PairActivityResponse; context: PairContextResponse;
  timeline: TimelineResponse; evidence: EvidenceResponse;
};

describe("coin list missing (R-6)", () => {
  it("the Pair view renders and names the state", async () => {
    const fetchers: PairFetchers = {
      pair: () => Promise.resolve(data.pair),
      activity: () => Promise.resolve(data.activity),
      context: () => Promise.resolve(data.context),
    };
    const { container } = render(<Suspense fallback={null}><PairView fetchers={fetchers} /></Suspense>);
    await screen.findAllByText(/not collected yet/i);
    expect(container.innerHTML).toMatch(/coin list unavailable/);
  });

  it("the Timeline view renders with no coin rows and names the missing list", async () => {
    window.matchMedia = vi.fn().mockImplementation((q: string) => ({
      matches: false, media: q, addEventListener: vi.fn(), removeEventListener: vi.fn(),
      addListener: vi.fn(), removeListener: vi.fn(), onchange: null, dispatchEvent: vi.fn(),
    }));
    render(<TimelineSection fetchTimeline={() => Promise.resolve(data.timeline)} />);
    await screen.findByTestId("pt-tl-lanes");
    expect(screen.getByTestId("pt-tl-coin-list").textContent).toBe("Coin list not collected yet: no coin rows.");
  });

  it("the leg evidence panel renders both legs in the named state", async () => {
    const { container } = render(<LegEvidencePanel fetchEvidence={() => Promise.resolve(data.evidence)} />);
    await screen.findAllByText(/not collected yet/i);
    expect(container.textContent).toContain("SHIB");
  });
});
