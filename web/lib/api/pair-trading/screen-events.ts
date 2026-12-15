import { getJson } from "@/lib/api/pair-trading/client";
import type { ScreenEventsResponse } from "@/lib/types/pair-trading/screen";

/** The Screen's window (resolved anchor to newest bar close) and the shell's "as known on" instant, if set. */
export interface ScreenEventsQuery {
  start: string;
  end: string;
  asof: string | null;
}

export function screenEventsQuery(q: ScreenEventsQuery): string {
  const p = new URLSearchParams({ start: q.start, end: q.end });
  if (q.asof) p.set("asof", q.asof);
  return `?${p.toString()}`;
}

/** GET /api/pair-trading/screen/events (PT-UI-2b1): per coin, stored headlines by family in the window and the next
 *  scheduled unlock with its size, from the Timetable read model. Typed client errors as the other clients. */
export function fetchScreenEvents(q: ScreenEventsQuery, signal?: AbortSignal): Promise<ScreenEventsResponse> {
  return getJson<ScreenEventsResponse>(`/api/pair-trading/screen/events${screenEventsQuery(q)}`, signal);
}
