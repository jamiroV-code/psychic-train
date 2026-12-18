import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DiscoveryTable } from "@/components/narrative/DiscoveryTable";
import type { DiscoveryCategory } from "@/lib/types/discovery";

const CATS: DiscoveryCategory[] = [
  {
    id: "ai",
    name: "AI",
    score: 12.5,
    median: 10.0,
    coins_used: 3,
    gaining_count: 1,
    ranked: true,
    coins: [
      {
        symbol: "TAO",
        change: 15.0,
        raw_change: 15.0,
        covered_weight: 45,
        rising_weight: 30,
        trigger: false,
        sources: [{ source: "wikipedia", change: 15.0, as_of: "2026-12-16" }],
        context: { funding_binance: 0.0002, taker_ratio: 1.15, buy_share: 0.6 },
        metrics: {
          rising_groups: 2,
          groups_with_data: 3,
          early_vs_late: 0.288,
          prior_7d_excess_vs_btc: 0.22,
          prior_7d_excess_range: "> +20%",
        },
      },
      {
        symbol: "FET",
        change: 10.0,
        raw_change: 10.0,
        covered_weight: 40,
        rising_weight: 0,
        trigger: false,
        sources: [{ source: "wikipedia", change: 10.0, as_of: "2026-12-16" }],
      },
      {
        symbol: "RNDR",
        change: 12.5,
        raw_change: 12.5,
        covered_weight: 40,
        rising_weight: 0,
        trigger: false,
        sources: [{ source: "wikipedia", change: 12.5, as_of: "2026-12-16" }],
      },
    ],
  },
];

describe("ContextColumns in DiscoveryTable", () => {
  it("starts collapsed and reveals read-only context facts and metrics when toggled", () => {
    render(<DiscoveryTable categories={CATS} />);

    fireEvent.click(screen.getByRole("button", { name: "AI" }));
    expect(screen.queryByTestId("context-breadth-TAO")).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId("discovery-context-toggle-ai"));
    expect(screen.getByTestId("context-breadth-TAO")).toHaveTextContent("2 / 3");
    expect(screen.getByTestId("context-evl-TAO")).toHaveTextContent("+0.288");
    expect(screen.getByTestId("context-excess-TAO")).toHaveTextContent("> +20%");
    expect(screen.getByTestId("context-facts-TAO")).toHaveTextContent("Taker 1.15");
    expect(screen.getByTestId("context-facts-TAO")).toHaveTextContent("Buy 60.0%");
  });
});
