import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { forbiddenIn } from "@/components/pair-trading/__tests__/fixtures";
import { MAX_PANELS, StudySmallMultiples } from "@/components/pair-trading/timeline/StudySmallMultiples";
import type { EventStudyResponse, TimelineQuery } from "@/lib/types/pair-trading/timeline";

function answer(q: TimelineQuery): EventStudyResponse {
  const n = q.long === "AAA" ? 7 : 3;
  return {
    range: { start: "2026-11-01", end: "2026-11-30", default: false, max_days: 731 }, asof: null, offsets_h: [-1, 0, 1],
    cohort: { n, excluded: { known_after_alignment: 1 }, excluded_total: 1, overlapping_windows: n - 1,
              align_by: "effective_at", orient: "long_minus_short", preset: "24h_72h", step_h: 1, subject: "pair",
              include_day: false, known_after: false },
    paths: null, paths_omitted: false, paths_step_h: 1, paths_offsets_h: [-1, 0, 1],
    stats: { n: [n, n, n], missing: {}, median: n >= 5 ? [0.01, 0, 0.02] : [null, null, null],
             q25: n >= 5 ? [0, 0, 0.01] : [null, null, null], q75: n >= 5 ? [0.02, 0, 0.05] : [null, null, null],
             quantile_method: "linear", min_n: 5, below_min_reason: "fewer_than_min_paths" },
    headlines_stored_from: null, generated_at: "2026-12-01T00:00:00Z", sources: [],
  };
}

describe("small multiples (UI-38)", () => {
  it("calls /timeline/study once per pair, at most 9, and shows each panel's n, excluded and overlap", async () => {
    const pairs = [{ long: "AAA", short: "BBB" }, { long: "CCC", short: "DDD" },
                   ...Array.from({ length: 10 }, (_, i) => ({ long: `X${i}`, short: `Y${i}` }))];
    const fetchStudy = vi.fn((q: TimelineQuery) => Promise.resolve(answer(q)));
    const { container } = render(<StudySmallMultiples pairs={pairs} fetchStudy={fetchStudy} />);
    await waitFor(() => expect(screen.getByTestId("pt-tl-multiple-header-AAA-BBB")).toBeTruthy());
    expect(fetchStudy).toHaveBeenCalledTimes(MAX_PANELS);
    expect(fetchStudy.mock.calls.map(([q]) => `${q.long}/${q.short}`)).toEqual(pairs.slice(0, 9).map((p) => `${p.long}/${p.short}`));
    expect(screen.getByTestId("pt-tl-multiple-header-AAA-BBB").textContent).toBe(" n = 7 · excluded 1 · 6 overlapping");
    await waitFor(() => expect(screen.getByTestId("pt-tl-multiple-header-CCC-DDD").textContent).toBe(" n = 3 · excluded 1 · 2 overlapping"));
    expect(container.querySelectorAll("figure")).toHaveLength(9);
    expect(forbiddenIn(container)).toEqual([]);
    expect(container.textContent ?? "").not.toMatch(/\b(expected|likely|will|signal|edge|abnormal)\b/i);
  });
});
