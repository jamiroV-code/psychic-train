// Readout strip (frozen 3.10, CR-UI-1): slots written by textContent survive React renders of the strip.
import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { ReadoutStrip, useReadout, type Readout } from "@/components/pair-trading/shared/ReadoutStrip";

let handle: Readout | null = null;
function Harness({ n }: { n: number }) {
  const readout = useReadout();
  handle = readout;
  return <><span data-testid="n">{n}</span><ReadoutStrip readout={readout} slots={[{ key: "summary", label: null }, { key: "supply", label: "supply" }]} /></>;
}

describe("ReadoutStrip", () => {
  it("writes slots without React and keeps them across a render", () => {
    const { rerender } = render(<Harness n={1} />);
    handle!.write({ summary: "2026-12-05", supply: "no event within 12 px" }, true);
    expect(screen.getByTestId("pt-readout-strip-summary").textContent).toBe("2026-12-05");
    expect(screen.getByTestId("pt-readout-strip").dataset.pointer).toBe("on");
    rerender(<Harness n={2} />);
    expect(screen.getByTestId("pt-readout-strip-supply").textContent).toBe("no event within 12 px");
    expect(screen.getByTestId("pt-readout-strip").textContent).toContain("supply: ");
    handle!.write({ summary: "2026-10-25 to 2027-01-23", supply: "" }, false);
    expect(screen.getByTestId("pt-readout-strip").dataset.pointer).toBe("off");
  });
});
