// Reproducible permalinks and "Check again" (UI spec 8.5; UI-39). A permalink copied from a live view pins `tl_asof`
// to the minute of copying, so it shows the view as it was known then; a link that already names `tl_asof` is kept.
// "Check again" asks the server for the export's `content_sha256` (computed and hashed in Python) and compares it with
// the hash the journal entry recorded.
import { plainTier } from "@/lib/pair-trading/timeline-tiers";
import { getJson } from "@/lib/api/pair-trading/client";

/** The view's URL with `tl_asof` pinned (UTC minute) when the view is live, and its shown window (`range`, dates)
 *  written as `tl_from`/`tl_to` when the URL leaves them to the server's default, which moves with the clock. A link
 *  that already names its window or its `tl_asof` keeps them. */
export function permalink(href: string, now: Date, range: { from: string; to: string } | null = null): string {
  const u = new URL(withRange(href, range));
  if (!u.searchParams.get("tl_asof")) u.searchParams.set("tl_asof", `${now.toISOString().slice(0, 16)}:00Z`);
  return u.toString();
}

/** `href` with the shown window when it names none (`tl_from` and `tl_to` go together). */
export function withRange(href: string, range: { from: string; to: string } | null): string {
  const u = new URL(href);
  if (!range || u.searchParams.get("tl_from") || u.searchParams.get("tl_to")) return href;
  u.searchParams.set("tl_from", range.from);
  u.searchParams.set("tl_to", range.to);
  return u.toString();
}

/** The export request of a timeline view's URL (the section export's `view=timeline`): the settings its export menu
 *  sends (legs, narratives, range, `tl_asof`, scope, news, alignment, orientation, study preset, hedge, fit timing,
 *  anchor) and the tier of the window a reopened link shows. */
export function exportParamsFrom(href: string): URLSearchParams {
  const u = new URL(href);
  const out = new URLSearchParams({ view: "timeline", format: "csv", hash_only: "true" });
  for (const [from, to] of [["long", "long"], ["short", "short"], ["tl_asof", "asof"], ["tl_from", "start"], ["tl_to", "end"],
                            ["narr", "narr"], ["tl_anchor", "anchor"]]) {
    const v = u.searchParams.get(from);
    if (v) out.set(to, v);
  }
  // A value the view would replace with its default is left out, so the export uses that default too.
  for (const [from, to, allowed] of CHOICES) {
    const v = u.searchParams.get(from);
    if (v && allowed.includes(v)) out.set(to, v);
  }
  const from = Date.parse(u.searchParams.get("tl_from") ?? ""), to = Date.parse(u.searchParams.get("tl_to") ?? "");
  if (Number.isFinite(from) && Number.isFinite(to) && to > from) out.set("tf", plainTier(to - from));
  return out;
}

const CHOICES: readonly (readonly [string, string, readonly string[]])[] = [
  ["tl_scope", "scope", ["all", "legs", "long", "short"]], ["tl_news", "news", ["legs", "all"]],
  ["tl_align", "align_by", ["effective_at", "known_at", "announced_at"]],
  ["tl_orient", "orient", ["long_minus_short", "event_leg_minus_other"]],
  ["tl_study_h", "preset", ["24h_72h", "7d_14d", "14d_30d"]], ["tl_hedge", "hedge", ["unit", "ols"]],
  ["tl_z_fit", "z_fit", ["same", "prior"]],
];

export async function dataHash(href: string, signal?: AbortSignal): Promise<string> {
  const r = await getJson<{ view: string; content_sha256: string }>(`/api/pair-trading/export?${exportParamsFrom(href)}`, signal);
  return r.content_sha256;
}

/** "same data" or "data changed since <date>" (the date the hash was recorded). */
export function checkText(recorded: string, current: string, recordedAt: string): string {
  return recorded === current ? "same data" : `data changed since ${recordedAt.slice(0, 10)}`;
}
