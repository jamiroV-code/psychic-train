// PT-UI-2b2 step 7: Conditions dot strips (D-P2b2-8; P2b2-11). One dot per served value at its position on the served
// distribution's scale, the legs inked with their edges, nulls counted, no threshold line, a text alternative.
import { describe, expect, it } from "vitest";
import { render, screen, within } from "@testing-library/react";
import { DotStrip } from "@/components/pair-trading/conditions/DotStrip";

const IDS = ["bitcoin", "shiba-inu", "pepe", "mantle", "quartzine"];
const VALUES = [1, 3, null, 5, 2];
const DIST = { min: 1, q25: 1.75, median: 2.5, q75: 3.5, max: 5, n: 4 };
const SYMBOLS = new Map([["bitcoin", "BTC"], ["shiba-inu", "SHIB"], ["pepe", "PEPE"], ["mantle", "MNT"], ["quartzine", "QZX"]]);
const f = (x: number) => `${x.toFixed(2)}%`;

function strip(extra: Partial<Parameters<typeof DotStrip>[0]> = {}) {
  return render(<DotStrip values={VALUES} coinIds={IDS} dist={DIST} symbols={SYMBOLS}
                          legs={{ long: "shiba-inu", short: "mantle" }} format={f} label="Window return" testId="s"
                          {...extra} />);
}

describe("DotStrip", () => {
  it("one dot per served value at its served position; nulls counted, never drawn", () => {
    strip();
    const plot = screen.getByRole("img");
    expect(plot.querySelectorAll("circle")).toHaveLength(4);
    expect(screen.queryByTestId("s-dot-pepe")).toBeNull();
    const x = (id: string) => Number(screen.getByTestId(`s-dot-${id}`).getAttribute("cx"));
    expect(x("bitcoin")).toBe(5);                          // min at the left pad
    expect(x("mantle")).toBe(215);                         // max at the right pad
    expect(x("shiba-inu")).toBeCloseTo(5 + (2 / 4) * 210, 6);
    expect(screen.getByTestId("s-n").textContent).toBe("of 4 coins · 1 without a value");
  });

  it("the legs' dots carry their inks and edges; others are one neutral style; no threshold line", () => {
    strip();
    const long = screen.getByTestId("s-dot-shiba-inu");
    const short = screen.getByTestId("s-dot-mantle");
    expect([long.dataset.leg, short.dataset.leg]).toEqual(["long", "short"]);
    expect(long.style.fill).toBe("var(--series-1)");
    expect(short.style.strokeDasharray).toBe("2 2");
    const others = ["bitcoin", "quartzine"].map((id) => screen.getByTestId(`s-dot-${id}`));
    expect(new Set(others.map((d) => `${d.getAttribute("class")}|${d.getAttribute("style")}`)).size).toBe(1);
    const lines = screen.getByRole("img").querySelectorAll("line");
    expect([...lines].map((l) => l.getAttribute("class"))).toEqual(["pt-range-track__line", "pt-range-track__median"]);
  });

  it("the image names min, median, max and the legs' values; the Values list has every coin", () => {
    strip();
    expect(screen.getByRole("img")).toHaveAccessibleName(
      "Window return: 4 coins, lowest 1.00%, median 2.50%, highest 5.00%; long SHIB 3.00%; short MNT 5.00%; 1 without a value");
    expect(screen.getByRole("img")).toHaveAttribute("tabindex", "0");
    const items = within(screen.getByTestId("s")).getAllByRole("listitem").map((li) => li.textContent);
    expect(items).toEqual(["BTC: 1.00%", "SHIB: 3.00%", "PEPE: no value", "MNT: 5.00%", "QZX: 2.00%"]);
  });

  it("n = 0 reads the phrase, no dot; an older answer without the block reads not loaded", () => {
    strip({ dist: { min: null, q25: null, median: null, q75: null, max: null, n: 0 }, values: [null, null, null, null, null] });
    expect(screen.getByTestId("s").textContent).toBe("no coin with this number · 5 without a value");
    expect(document.querySelector("circle")).toBeNull();
  });
});
