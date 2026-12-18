import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ReadinessBlock } from "@/components/narrative/ReadinessBlock";
import type { DiscoveryReadinessResponse } from "@/lib/types/discovery";

const FIXTURE: DiscoveryReadinessResponse = {
  as_of: "2026-12-16",
  window: 30,
  weights_version: 4,
  min_covered_weight: 30,
  status: "ok",
  reason: "",
  total_coins: 3,
  coins_reaching_floor: 1,
  share_reaching_floor: 1 / 3,
  by_coin_type: [
    {
      coin_type: "defi_l1_l2_with_trends",
      label: "DeFi / L1 / L2 with Trends",
      coin_count: 1,
      max_coverable_weight: 39,
      median_coverable_weight: 39,
      min_coverable_weight: 39,
      coins_reaching_floor: 1,
      share_reaching_floor: 1,
    },
    {
      coin_type: "other_with_trends",
      label: "Other coins with Trends",
      coin_count: 1,
      max_coverable_weight: 19,
      median_coverable_weight: 19,
      min_coverable_weight: 19,
      coins_reaching_floor: 0,
      share_reaching_floor: 0,
    },
    {
      coin_type: "without_trends",
      label: "Coins without Trends",
      coin_count: 1,
      max_coverable_weight: 14,
      median_coverable_weight: 14,
      min_coverable_weight: 14,
      coins_reaching_floor: 0,
      share_reaching_floor: 0,
    },
  ],
};

describe("ReadinessBlock", () => {
  it("renders v4 readiness rows and floor counts", async () => {
    const fetchReadiness = vi.fn().mockResolvedValue(FIXTURE);
    render(<ReadinessBlock fetchReadiness={fetchReadiness} />);

    expect(await screen.findByTestId("readiness-block")).toBeInTheDocument();
    expect(screen.getByTestId("readiness-row-defi_l1_l2_with_trends")).toHaveTextContent("39.0");
    expect(screen.getByTestId("readiness-row-other_with_trends")).toHaveTextContent("19.0");
    expect(screen.getByTestId("readiness-row-without_trends")).toHaveTextContent("14.0");
  });

  it("renders error state on fetch failure", async () => {
    const fetchReadiness = vi.fn().mockRejectedValue(new Error("boom"));
    render(<ReadinessBlock fetchReadiness={fetchReadiness} />);

    expect(await screen.findByTestId("readiness-block-error")).toBeInTheDocument();
  });
});
