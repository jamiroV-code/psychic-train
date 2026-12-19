// The status dot's note for a block fed by many sources (19-12-26: it listed every source, 1,860 characters, taller than
// the window). The note names the sources that are not ok, by label and state in words, and counts the rest.
import { SOURCE_STATE_PHRASE } from "@/lib/pair-trading/format-value-state";
import type { SourceStatus } from "@/lib/types/pair-trading/common";
import type { ChartHealth } from "@/lib/types/screener";

/** Sources named in full before the rest are counted. */
export const NAMED_MAX = 3;

type Src = Pick<SourceStatus, "source_id" | "label" | "state">;

const words = (s: Src) => `${s.label || s.source_id} ${SOURCE_STATE_PHRASE[s.state] ?? s.state}`;

/** `source` and `reason` for ChartStatus, and the health's `reasons`, all in words. `ignore`: states that do not count
 *  as a problem here (e.g. "not-approved" where approval is a rollout switch). */
export function statusSummary(sources: readonly Src[], ignore: readonly string[] = []): {
  health: Pick<ChartHealth, "state" | "reasons">; source: string | null; reason: string | null;
} {
  const bad = sources.filter((s) => s.state !== "ok" && !ignore.includes(s.state));
  const n = sources.length;
  const named = (xs: readonly Src[]) => xs.slice(0, NAMED_MAX).map((s) => s.label || s.source_id).join(", ")
    + (xs.length > NAMED_MAX ? ` and ${xs.length - NAMED_MAX} more` : "");
  const source = n === 0 ? null
    : bad.length ? `${named(bad)} (${bad.length} of ${n} sources not ok)`
    : n <= NAMED_MAX ? named(sources) : `${n} sources, all ok`;
  return {
    health: { state: bad.length ? "warning" : "current", reasons: bad.slice(0, NAMED_MAX).map(words) },
    source,
    reason: bad[0] ? words(bad[0]) : null,
  };
}
