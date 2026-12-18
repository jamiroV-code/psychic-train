// Reproducible permalinks and "Check again" (UI spec 8.5; UI-39). A permalink copied from a live view pins `tl_asof`
// to the minute of copying, so it shows the view as it was known then; a link that already names `tl_asof` is kept.
// "Check again" asks the server for the export's `content_sha256` (computed and hashed in Python) and compares it with
// the hash the journal entry recorded.
import { plainTier } from "@/components/pair-trading/timeline/tiers";
import { getJson } from "@/lib/api/pair-trading/client";

/** The view's URL with `tl_asof` pinned (UTC minute) when the view is live. */
export function permalink(href: string, now: Date): string {
  const u = new URL(href);
  if (!u.searchParams.get("tl_asof")) u.searchParams.set("tl_asof", `${now.toISOString().slice(0, 16)}:00Z`);
  return u.toString();
}

/** The export request of a timeline view's URL (the section export's `view=timeline`): the settings its export menu
 *  sends (legs, narratives, range, `tl_asof`, scope, news, alignment, orientation, study preset, hedge, fit timing,
 *  anchor) and the tier of the window a reopened link shows. */
export function exportParamsFrom(href: string): URLSearchParams {
  const u = new URL(href);
  const out = new URLSearchParams({ view: "timeline", format: "csv", hash_only: "true" });
  for (const [from, to] of [["long", "long"], ["short", "short"], ["tl_asof", "asof"], ["tl_from", "start"], ["tl_to", "end"],
                            ["narr", "narr"], ["tl_scope", "scope"], ["tl_news", "news"], ["tl_align", "align_by"],
                            ["tl_orient", "orient"], ["tl_study_h", "preset"], ["tl_hedge", "hedge"], ["tl_z_fit", "z_fit"],
                            ["tl_anchor", "anchor"]]) {
    const v = u.searchParams.get(from);
    if (v) out.set(to, v);
  }
  const from = Date.parse(u.searchParams.get("tl_from") ?? ""), to = Date.parse(u.searchParams.get("tl_to") ?? "");
  if (Number.isFinite(from) && Number.isFinite(to) && to > from) out.set("tf", plainTier(to - from));
  return out;
}

export async function dataHash(href: string, signal?: AbortSignal): Promise<string> {
  const r = await getJson<{ view: string; content_sha256: string }>(`/api/pair-trading/export?${exportParamsFrom(href)}`, signal);
  return r.content_sha256;
}

/** "same data" or "data changed since <date>" (the date the hash was recorded). */
export function checkText(recorded: string, current: string, recordedAt: string): string {
  return recorded === current ? "same data" : `data changed since ${recordedAt.slice(0, 10)}`;
}
