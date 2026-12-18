// Reproducible permalinks and "Check again" (UI spec 8.5; UI-39). A permalink copied from a live view pins `tl_asof`
// to the minute of copying, so it shows the view as it was known then; a link that already names `tl_asof` is kept.
// "Check again" asks the server for the export's `content_sha256` (computed and hashed in Python) and compares it with
// the hash the journal entry recorded.
import { getJson } from "@/lib/api/pair-trading/client";

/** The view's URL with `tl_asof` pinned (UTC minute) when the view is live. */
export function permalink(href: string, now: Date): string {
  const u = new URL(href);
  if (!u.searchParams.get("tl_asof")) u.searchParams.set("tl_asof", `${now.toISOString().slice(0, 16)}:00Z`);
  return u.toString();
}

/** The export request of a timeline view's URL: its legs, range and `tl_asof` (the section export's `view=timeline`). */
export function exportParamsFrom(href: string): URLSearchParams {
  const u = new URL(href);
  const out = new URLSearchParams({ view: "timeline", format: "csv", hash_only: "true" });
  for (const [from, to] of [["long", "long"], ["short", "short"], ["tl_asof", "asof"], ["tl_from", "start"], ["tl_to", "end"]]) {
    const v = u.searchParams.get(from);
    if (v) out.set(to, v);
  }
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
