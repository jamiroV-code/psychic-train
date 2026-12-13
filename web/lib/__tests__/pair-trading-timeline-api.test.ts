import { afterEach, describe, expect, it, vi } from "vitest";
import { getTimeline, getTimelineEvents, getTimelineLedger } from "@/lib/api/pair-trading/timeline";

function respond(body: unknown = {}) {
  const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) => new Response(JSON.stringify(body), { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const query = (fetchMock: { mock: { calls: unknown[][] } }) => new URL(String(fetchMock.mock.calls[0][0]));

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Timetable v2 clients", () => {
  it("getTimeline sends the range, the pair and the narrative filter, never kinds or v", async () => {
    const fetchMock = respond();
    await getTimeline({ start: "2026-12-01", end: "2026-12-31", long: "FIL", short: "POL", narr: ["memes", "ai"] });
    const u = query(fetchMock);
    expect(u.pathname).toBe("/api/pair-trading/timeline");
    expect(Object.fromEntries(u.searchParams)).toEqual({ start: "2026-12-01", end: "2026-12-31", long: "FIL", short: "POL",
                                                         narr: "memes,ai" });
  });

  it("getTimeline sends legs only as a pair and a range only as a pair", async () => {
    const fetchMock = respond();
    await getTimeline({ start: "2026-12-01", long: "FIL" });
    expect(query(fetchMock).search).toBe("");
  });

  it("a caller's signal aborts the request", async () => {
    const fetchMock = vi.fn((_url: string, init?: RequestInit) => {
      const { promise, reject } = Promise.withResolvers<Response>();
      init?.signal?.addEventListener("abort", () => reject(init.signal?.reason));
      return promise;
    });
    vi.stubGlobal("fetch", fetchMock);
    const ctl = new AbortController();
    const pending = getTimeline({}, ctl.signal);
    ctl.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
  });

  it("getTimelineEvents joins up to 200 ids and refuses more", async () => {
    const fetchMock = respond({ items: [], missing_ids: [] });
    await getTimelineEvents(["fil-l1", "filecoin:relock"]);
    const u = query(fetchMock);
    expect(u.pathname).toBe("/api/pair-trading/timeline/events");
    expect(u.searchParams.get("ids")).toBe("fil-l1,filecoin:relock");
    expect(() => getTimelineEvents(Array.from({ length: 201 }, (_, i) => `e${i}`))).toThrow(RangeError);
    expect(() => getTimelineEvents([])).toThrow(RangeError);
  });

  it("getTimelineLedger asks one date-ordered page", async () => {
    const fetchMock = respond();
    await getTimelineLedger({ long: "FIL", short: "POL" }, 3);
    const u = query(fetchMock);
    expect(u.pathname).toBe("/api/pair-trading/timeline/ledger");
    expect(Object.fromEntries(u.searchParams)).toEqual({ long: "FIL", short: "POL", sort: "date", dir: "asc", page: "3" });
  });
});
