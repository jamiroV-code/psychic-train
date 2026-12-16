// UI-65: one card per venue row, each "via CoinGecko" row directly under its exchange row; "Show as table" opens the
// full table in the wide drawer inside a labelled, focusable scroll region whose first column is the venue.
import { describe, expect, it } from "vitest";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { ActivityCards } from "@/components/pair-trading/pair/ActivityCards";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { activityResponse } from "./pair-fixtures";

describe("activity cards (UI-65)", () => {
  it("one card per served row in the served order; via CoinGecko cards follow their exchange card; no totals", () => {
    const data = activityResponse();
    const { container } = render(<ActivityCards data={data} />);
    const long = screen.getByTestId("pt-activity-cards-long");
    const cards = within(long).getAllByRole("article");
    expect(cards.map((c) => c.querySelector("h5")!.textContent!.split(" · ")[0])).toEqual(data.legs.long.rows.map((r) => r.label));
    expect(cards.slice(0, 4).map((c) => c.dataset.kind === "venue-bars")).toEqual([true, false, true, false]);
    expect(cards[1].classList.contains("pt-activity-card--sub")).toBe(true);
    expect(screen.getByTestId("pt-activity-card-long-0-volume").textContent).toBe("$259.66 M");
    expect(screen.getByTestId("pt-activity-card-long-2-buyer").textContent).toBe("missing");
    expect(screen.getByTestId("pt-activity-cards-short-none").textContent).toContain("no verified spot market");
    expect(container.textContent!.toLowerCase()).not.toMatch(/total|aggregate|combined/);
    expect(forbiddenIn(container)).toEqual([]);
  });

  it("Show as table opens the full table in a labelled, focusable scroll region", async () => {
    render(<ActivityCards data={activityResponse()} />);
    fireEvent.click(screen.getByTestId("pt-activity-show-table"));
    const region = await screen.findByTestId("pt-activity-table");
    expect(region).toHaveAttribute("role", "region");
    expect(region).toHaveAttribute("aria-label", "Where each leg trades, full table");
    expect(region).toHaveAttribute("tabindex", "0");
    expect(region.classList.contains("pt-scroll-region")).toBe(true);
    const head = within(region).getAllByRole("columnheader");
    expect(head[0].textContent).toBe("Venue");
    expect(screen.getByTestId("pt-activity-drawer").className).toContain("pt-sheet--wide");
  });
});
