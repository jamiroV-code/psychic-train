import { afterEach, describe, expect, it, vi } from "vitest";
import { getTimeline, getTimelineContext, getTimelineEvents, getTimelineLedger } from "@/lib/api/pair-trading/timeline";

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

  it("getTimelineLedger sends the window, the server sort and the facets (TT-47, TT-73)", async () => {
    const fetchMock = respond();
    await getTimelineLedger({ start: "2026-11-02", end: "2026-11-09" }, 1, undefined,
                            { sort: "kind", dir: "desc", facets: ["kind:listing", "coin:pepe"] });
    expect(Object.fromEntries(query(fetchMock).searchParams)).toEqual({
      start: "2026-11-02", end: "2026-11-09", sort: "kind", dir: "desc", page: "1", facets: "kind:listing,coin:pepe" });
  });

  it("asof rides on the stubs, ledger and detail requests only when set (T2-6)", async () => {
    let fetchMock = respond({ items: [], missing_ids: [] });
    await getTimeline({ long: "FIL", short: "POL", asof: "2026-10-01T00:00:00Z" });
    expect(query(fetchMock).searchParams.get("asof")).toBe("2026-10-01T00:00:00Z");
    fetchMock = respond({ items: [], missing_ids: [] });
    await getTimelineEvents(["a"], undefined, "2026-10-01T00:00:00Z");
    expect(query(fetchMock).searchParams.get("asof")).toBe("2026-10-01T00:00:00Z");
    fetchMock = respond();
    await getTimelineLedger({ asof: "2026-10-01T00:00:00Z" }, 1);
    expect(query(fetchMock).searchParams.get("asof")).toBe("2026-10-01T00:00:00Z");
    fetchMock = respond();
    await getTimeline({ asof: null });
    expect(query(fetchMock).searchParams.has("asof")).toBe(false);
  });

  it("getTimelineContext asks one tile with its channels and leaves the defaults out", async () => {
    let fetchMock = respond();
    await getTimelineContext({ channels: ["pair-ratio", "corr"], tf: "1h", anchor: null, long: "FIL", short: "POL", z_l: 60, c_l: 20,
                               hedge: "unit", z_fit: "same", asof: null }, "2026-W50");
    let u = query(fetchMock);
    expect(u.pathname).toBe("/api/pair-trading/timeline/context");
    expect(Object.fromEntries(u.searchParams)).toEqual({ channels: "pair-ratio,corr", tf: "1h", tile: "2026-W50", long: "FIL",
                                                         short: "POL" });
    fetchMock = respond();
    await getTimelineContext({ channels: ["spread-standardized"], tf: "4h", anchor: "2026-11-10T10:00Z", long: "FIL", short: null,
                               z_l: 90, c_l: 60, hedge: "ols", z_fit: "prior", asof: "2026-11-20T00:00:00Z" }, "2026-11");
    u = query(fetchMock);
    expect(Object.fromEntries(u.searchParams)).toEqual({ channels: "spread-standardized", tf: "4h", tile: "2026-11",
                                                         anchor: "2026-11-10T10:00Z", z_l: "90", c_l: "60", hedge: "ols", z_fit: "prior",
                                                         asof: "2026-11-20T00:00:00Z" });
  });
});
