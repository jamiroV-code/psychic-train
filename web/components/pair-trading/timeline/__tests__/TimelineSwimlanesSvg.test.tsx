// The Pair page's compact lanes through the adapter (Slice 1b step 9; T1b-4, D1b-4): same props, v1 rows, no gestures,
// and the placement's no-overlap rule (TT-7) holds on its rows.
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { TimelineSwimlanesSvg } from "@/components/pair-trading/timeline/TimelineSwimlanesSvg";
import { buildLanes } from "@/components/pair-trading/timeline/types";
import { toMs } from "@/components/pair-trading/timeline/layout";
import { ev, row } from "./fixtures";

describe("TimelineSwimlanesSvg (adapter)", () => {
  it("draws v1 rows with targets at least 30 px apart, opens a cluster, and has no crosshair or readout", () => {
    const events = Array.from({ length: 40 }, (_, i) => ev(`n${i}`, "listing", "pepe", new Date(Date.parse("2026-12-01T00:00:00Z") + i * 3 * 3_600_000).toISOString()));
    const lanes = buildLanes([row("pepe", "PEPE", events, "long")], [], [], ["headlines"], ["listing"], (id) => id, { legsOnly: true });
    const onOpen = vi.fn();
    const span = { from: toMs("2026-11-20"), to: toMs("2026-12-20", true) };
    render(<TimelineSwimlanesSvg lanes={lanes} window={span} range={span} width={600} today={span.from} selectedId={null}
                                 onOpen={onOpen} compact labelWidth={112} />);
    const xs = [...document.querySelectorAll<HTMLElement>("[data-mark]")].map((el) => parseFloat(el.style.getPropertyValue("--x")))
      .sort((a, b) => a - b);
    expect(xs.length).toBeGreaterThan(1);
    for (let i = 1; i < xs.length; i++) expect(xs[i] - xs[i - 1]).toBeGreaterThanOrEqual(30 - 1e-6);
    const ids = [...document.querySelectorAll<HTMLElement>("[data-mark]")].flatMap((b) => (b.dataset.ids ?? b.dataset.id ?? "").split(" "));
    expect(ids.sort()).toEqual(events.map((e) => e.record.id).sort());
    screen.getAllByTestId(/^pt-tl-cluster-/)[0].click();
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ ids: expect.any(Array) }), expect.any(HTMLElement));
    expect(screen.queryByTestId("pt-tl-crosshair")).toBeNull();
    expect(screen.queryByTestId("pt-tl-readout-strip")).toBeNull();
  });
});
