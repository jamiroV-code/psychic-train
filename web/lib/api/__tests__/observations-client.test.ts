import { describe, expect, it, vi } from "vitest";
import {
  createDrawing,
  createObservation,
  deleteDrawing,
  deleteObservation,
  getStudy,
  listObservations,
  listStudies,
  ObservationsApiError,
  observationPictureUrl,
  updateDrawing,
  updateObservation,
  uploadObservationPicture,
  type DrawingCreate,
  type ObservationCreate,
  type StudyResponse,
} from "@/lib/api/observations";
import {
  fetchWarRoomConfig,
  fetchWarRoomCycles,
  fetchWarRoomFlows,
  WarRoomApiError,
} from "@/lib/api/war-room";

function jsonResp(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const SAMPLE_STUDY: StudyResponse = {
  study: "bullrun-2022-2025",
  revision: 2,
  drawings: [],
  active_count: 0,
  max_active: 500,
  study_bytes: 0,
  max_bytes: 2_097_152,
  near_limit: false,
  integrity_ok: true,
  integrity_errors: [],
};

const SAMPLE_DRAWING_CREATE: DrawingCreate = {
  revision: 2,
  chart_max_date_seen: "2027-01-01",
  instrument: "BTC",
  source_id: "kraken-spot-history",
  timeframe: "1d",
  target: "price",
  scale: "log",
  kind: "vline",
  points: [{ t_utc: "2023-10-17", v: 28_500 }],
  role: "break",
  text: "break date",
};

describe("observations API client", () => {
  it("calls study and drawing endpoints with exact paths, headers, and query params", async () => {
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResp([]))
      .mockResolvedValueOnce(jsonResp(SAMPLE_STUDY))
      .mockResolvedValueOnce(jsonResp({ drawing: { drawing_id: "d1" }, study: { ...SAMPLE_STUDY, revision: 3 } }))
      .mockResolvedValueOnce(jsonResp({ drawing: { drawing_id: "d1" }, study: { ...SAMPLE_STUDY, revision: 4 } }))
      .mockResolvedValueOnce(jsonResp({ drawing: { drawing_id: "d1", deleted: true }, study: { ...SAMPLE_STUDY, revision: 5 } }));

    await listStudies({ fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/observations/studies");

    await getStudy("bullrun-2022-2025", { fetchImpl: fetchMock, includeHistory: true });
    expect(fetchMock.mock.calls[1][0]).toBe(
      "http://127.0.0.1:8000/api/observations/studies/bullrun-2022-2025?include_history=true",
    );

    await createDrawing("bullrun-2022-2025", SAMPLE_DRAWING_CREATE, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[2][0]).toBe(
      "http://127.0.0.1:8000/api/observations/studies/bullrun-2022-2025/drawings",
    );
    expect(fetchMock.mock.calls[2][1]).toMatchObject({
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });

    await updateDrawing("bullrun-2022-2025", "d1", { ...SAMPLE_DRAWING_CREATE, revision: 3 }, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[3][0]).toBe(
      "http://127.0.0.1:8000/api/observations/studies/bullrun-2022-2025/drawings/d1",
    );
    expect(fetchMock.mock.calls[3][1]).toMatchObject({ method: "PUT" });

    await deleteDrawing("bullrun-2022-2025", "d1", 4, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[4][0]).toBe(
      "http://127.0.0.1:8000/api/observations/studies/bullrun-2022-2025/drawings/d1?revision=4",
    );
    expect(fetchMock.mock.calls[4][1]).toMatchObject({ method: "DELETE" });
  });

  it("calls observation notebook and raw picture endpoints with strict Content-Type", async () => {
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResp({ revision: 0, observations: [] }))
      .mockResolvedValueOnce(jsonResp({ observation: { observation_id: "o1" }, observations: { revision: 1 } }))
      .mockResolvedValueOnce(jsonResp({ observation: { observation_id: "o1" }, observations: { revision: 2 } }))
      .mockResolvedValueOnce(jsonResp({ observation: { observation_id: "o1" }, observations: { revision: 3 } }))
      .mockResolvedValueOnce(jsonResp({ observation: { observation_id: "o1", deleted: true }, observations: { revision: 4 } }));

    await listObservations({ pillar: "btc_war_room", kind: "note" }, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/observations?pillar=btc_war_room&kind=note");

    const noteBody: ObservationCreate = {
      revision: 0,
      pillar: "btc_war_room",
      kind: "note",
      text: "owner note",
      contains_private: true,
    };
    await createObservation(noteBody, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[1][0]).toBe("http://127.0.0.1:8000/api/observations");
    expect(fetchMock.mock.calls[1][1]).toMatchObject({
      method: "POST",
      headers: { "Content-Type": "application/json" },
    });

    await updateObservation("o1", { ...noteBody, revision: 1 }, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[2][0]).toBe("http://127.0.0.1:8000/api/observations/o1");

    const pngBytes = new Uint8Array([137, 80, 78, 71]);
    await uploadObservationPicture("o1", 2, pngBytes, "image/png", { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[3][0]).toBe("http://127.0.0.1:8000/api/observations/o1/picture?revision=2");
    expect(fetchMock.mock.calls[3][1]).toMatchObject({
      method: "PUT",
      headers: { "Content-Type": "image/png" },
      body: pngBytes,
    });

    await deleteObservation("o1", 3, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[4][0]).toBe("http://127.0.0.1:8000/api/observations/o1?revision=3");
    expect(observationPictureUrl("o1")).toBe("http://127.0.0.1:8000/api/observations/pictures/o1");
  });

  it("never swallows HTTP 409 revision-conflict and preserves server current state (F-G2 / N4)", async () => {
    const latest: StudyResponse = { ...SAMPLE_STUDY, revision: 7 };
    const fetchMock = vi.fn<typeof fetch>().mockResolvedValueOnce(
      jsonResp(
        { detail: { code: "revision-conflict", message: "Study was modified in another tab.", current: latest } },
        409,
      ),
    );

    let caught: unknown;
    try {
      await createDrawing("bullrun-2022-2025", SAMPLE_DRAWING_CREATE, { fetchImpl: fetchMock });
    } catch (err) {
      caught = err;
    }
    expect(caught).toBeInstanceOf(ObservationsApiError);
    const err = caught as ObservationsApiError;
    expect(err.status).toBe(409);
    expect(err.code).toBe("revision-conflict");
    expect(err.isConflict).toBe(true);
    expect(err.current).toEqual(latest);
  });

  it("parses 422 Pydantic field errors, wraps network failures, and rethrows AbortError", async () => {
    const validationFetch = vi.fn<typeof fetch>().mockResolvedValueOnce(
      jsonResp({ detail: [{ loc: ["body", "points"], msg: "log price points must be strictly positive" }] }, 422),
    );
    await expect(
      createDrawing("bullrun-2022-2025", SAMPLE_DRAWING_CREATE, { fetchImpl: validationFetch }),
    ).rejects.toMatchObject({
      name: "ObservationsApiError",
      status: 422,
      code: "validation-error",
      message: "log price points must be strictly positive",
    });

    const netFetch = vi.fn<typeof fetch>().mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await expect(listStudies({ fetchImpl: netFetch })).rejects.toMatchObject({
      name: "ObservationsApiError",
      status: 0,
      code: "network-error",
    });

    const abortFetch = vi.fn<typeof fetch>().mockRejectedValueOnce(new DOMException("Aborted", "AbortError"));
    await expect(listStudies({ fetchImpl: abortFetch })).rejects.toMatchObject({ name: "AbortError" });
  });
});

describe("war-room API client", () => {
  it("fetches config, cycles, and flows with exact URLs and no-store cache", async () => {
    const fetchMock = vi.fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResp({ generated_at: "2027-01-02T00:00:00Z", question: "q" }))
      .mockResolvedValueOnce(jsonResp({ generated_at: "2027-01-02T00:00:00Z", heading: "3 cycles", cycles: [] }))
      .mockResolvedValueOnce(jsonResp({ generated_at: "2027-01-02T00:00:00Z", series: "etf_flows", window_reported_days: 5, points: [] }));

    await fetchWarRoomConfig({ fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[0][0]).toBe("http://127.0.0.1:8000/api/war-room/config");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({ method: "GET", cache: "no-store" });

    await fetchWarRoomCycles({ fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[1][0]).toBe("http://127.0.0.1:8000/api/war-room/cycles");

    const flows = await fetchWarRoomFlows("etf_flows", 5, { fetchImpl: fetchMock });
    expect(fetchMock.mock.calls[2][0]).toBe("http://127.0.0.1:8000/api/war-room/flows?series=etf_flows&window=5");
    expect(flows.window_reported_days).toBe(5);
  });

  it("maps 422 invalid-window and network failures to WarRoomApiError", async () => {
    const badWindowFetch = vi.fn<typeof fetch>().mockResolvedValueOnce(
      jsonResp({ detail: { code: "invalid-window", message: "window for etf_flows must be one of [5, 14]." } }, 422),
    );
    await expect(fetchWarRoomFlows("etf_flows", 7, { fetchImpl: badWindowFetch })).rejects.toMatchObject({
      name: "WarRoomApiError",
      status: 422,
      code: "invalid-window",
      message: "window for etf_flows must be one of [5, 14].",
    });

    const netFetch = vi.fn<typeof fetch>().mockRejectedValueOnce(new TypeError("offline"));
    await expect(fetchWarRoomConfig({ fetchImpl: netFetch })).rejects.toBeInstanceOf(WarRoomApiError);

    const abortFetch = vi.fn<typeof fetch>().mockRejectedValueOnce(new DOMException("Aborted", "AbortError"));
    await expect(fetchWarRoomConfig({ fetchImpl: abortFetch })).rejects.toMatchObject({ name: "AbortError" });
  });
});
