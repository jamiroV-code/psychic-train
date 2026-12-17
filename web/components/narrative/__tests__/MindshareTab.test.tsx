import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MindshareTab } from "@/components/narrative/MindshareTab";
import * as islandLoader from "@/lib/island-loader";
import type { MindshareV2Response } from "@/lib/types/discovery";

const FIXTURE: MindshareV2Response = {
  as_of: "2026-12-16",
  days_requested: 30,
  status: "ok",
  reason: "",
  sources_used: ["telegram_channels", "wikipedia"],
  narratives: [
    {
      id: "l1",
      name: "Layer 1",
      fractional_share_pct: 78.57,
      capital_neutral_share_pct: 41.47,
      matched_cohort_change_pct: 0.0,
      winsorised_mean: 60.0,
      median_value: 50.0,
      coins_ok: 3,
      coins_total: 3,
      low_data: false,
    },
    {
      id: "ai",
      name: "AI",
      fractional_share_pct: 16.67,
      capital_neutral_share_pct: 33.63,
      matched_cohort_change_pct: 2.5,
      winsorised_mean: 25.0,
      median_value: 25.0,
      coins_ok: 2,
      coins_total: 2,
      low_data: true,
    },
  ],
  series: [
    { date: "2026-12-15", fractional: { l1: 78.57, ai: 21.43 }, capital_neutral: { l1: 41.47, ai: 58.53 } },
    { date: "2026-12-16", fractional: { l1: 78.57, ai: 21.43 }, capital_neutral: { l1: 41.47, ai: 58.53 } },
  ],
  chart_health: {
    state: "current",
    source: "attention_discovery_mindshare",
    as_of: "2026-12-16",
    reasons: [],
  },
};

describe("MindshareTab", () => {
  it("renders shares table, low data tag, and updates the island in place via .update(nextProps)", async () => {
    const update = vi.fn();
    const dispose = Object.assign(vi.fn(), { update });
    const mountMindshareV2 = vi.fn().mockReturnValue(dispose);
    vi.spyOn(islandLoader, "loadIslands").mockResolvedValue({
      mountMindshareV2,
    } as unknown as islandLoader.IslandApi);

    const fetchMindshare = vi.fn().mockResolvedValue(FIXTURE);
    render(<MindshareTab fetchMindshare={fetchMindshare} />);

    expect(await screen.findByTestId("mindshare-table")).toBeInTheDocument();
    expect(screen.getByTestId("mindshare-row-l1")).toHaveTextContent("78.57%");
    expect(screen.getByTestId("mindshare-row-l1")).toHaveTextContent("41.47%");
    expect(screen.getByTestId("mindshare-lowdata-ai")).toHaveTextContent("low data");
    expect(screen.queryByTestId("mindshare-lowdata-l1")).not.toBeInTheDocument();

    await waitFor(() => expect(mountMindshareV2).toHaveBeenCalledTimes(1));

    // Switching mode updates the island in place via .update() without remounting
    fireEvent.click(screen.getByTestId("mindshare-mode-capital-neutral"));
    await waitFor(() => expect(update).toHaveBeenCalledTimes(1));
    expect(mountMindshareV2).toHaveBeenCalledTimes(1);
    expect(update.mock.calls[0][0].label).toContain("Capital-neutral");
  });
});
