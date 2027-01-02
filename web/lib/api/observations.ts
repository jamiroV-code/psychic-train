/**
 * Typed client for `/api/observations/*` (Step F, F-3 PR 3).
 * Types mirror `api/models/observations.py` and `api/routers/observations.py` exactly.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export type Timeframe = "1d" | "1w";
export type DrawingTarget = "price" | "rsi14";
export type DrawingScale = "log" | "linear";
export type DrawingKind = "line" | "vline" | "text" | "ellipse" | "price_range";
export type DrawingRole = "base" | "leg" | "distribution" | "support" | "resistance" | "break" | "event" | "other";
export type ObservationPillar = "asset_selector" | "btc_war_room" | "direction_model" | "strategies";
export type ObservationKind = "drawing_study" | "picture" | "note";
export type PictureMime = "image/png" | "image/jpeg" | "image/webp";

export interface DrawingPoint {
  t_utc: string;
  v: number;
}

export interface RunningBarSnapshot {
  bar_start_utc: string;
  fetched_at_utc: string;
  source_id: string;
  value: number;
  high: number | null;
  low: number | null;
}

export interface DrawingFields {
  chart_max_date_seen: string;
  instrument: string;
  source_id: string;
  timeframe: Timeframe;
  target: DrawingTarget;
  scale: DrawingScale;
  kind: DrawingKind;
  points: DrawingPoint[];
  extend_right?: boolean;
  role?: DrawingRole;
  leg_number?: number | null;
  text?: string;
  retrospective_reference?: boolean;
}

export interface DrawingCreate extends DrawingFields {
  revision: number;
}

export type DrawingUpdate = DrawingCreate;

export interface DrawingRecord extends Required<DrawingFields> {
  drawing_id: string;
  rev: number;
  prev_sha256: string | null;
  sha256: string;
  deleted: boolean;
  created_utc: string;
  running_bar_at_save: RunningBarSnapshot | null;
  study: string;
}

export interface IntegrityIssue {
  line: number;
  reason: string;
}

export interface StudySummary {
  study: string;
  revision: number;
  active_count: number;
  study_bytes: number;
  max_bytes: number;
  max_active: number;
  near_limit: boolean;
  retrospective_reference: boolean;
  integrity_ok: boolean;
}

export interface StudyResponse {
  study: string;
  revision: number;
  drawings: DrawingRecord[];
  active_count: number;
  max_active: number;
  study_bytes: number;
  max_bytes: number;
  near_limit: boolean;
  integrity_ok: boolean;
  integrity_errors: IntegrityIssue[];
}

export interface DrawingMutationResponse {
  drawing: DrawingRecord;
  study: StudyResponse;
}

export interface ObservationFields {
  chart_max_date_seen?: string | null;
  pillar: ObservationPillar;
  kind: ObservationKind;
  study?: string | null;
  text?: string;
  contains_private?: boolean | null;
}

export interface ObservationCreate extends ObservationFields {
  revision: number;
}

export type ObservationUpdate = ObservationCreate;

export interface ObservationRecord {
  observation_id: string;
  rev: number;
  prev_sha256: string | null;
  sha256: string;
  deleted: boolean;
  observation_created_utc: string;
  version_utc: string;
  chart_max_date_seen: string;
  human_prior_cutoff: string;
  pillar: ObservationPillar;
  kind: ObservationKind;
  study: string | null;
  picture_file: string | null;
  picture_mime: PictureMime | null;
  picture_width: number | null;
  picture_height: number | null;
  picture_bytes: number | null;
  picture_sha256: string | null;
  text: string;
  contains_private: boolean;
}

export interface ObservationsResponse {
  revision: number;
  observations: ObservationRecord[];
  notebook_bytes: number;
  max_notebook_bytes: number;
  near_limit: boolean;
  pictures_bytes: number;
  max_pictures_bytes: number;
  pictures_near_limit: boolean;
  orphan_picture_count: number;
  integrity_ok: boolean;
  integrity_errors: IntegrityIssue[];
}

export interface ObservationMutationResponse {
  observation: ObservationRecord;
  observations: ObservationsResponse;
}

export interface ObservationsFetchOptions {
  signal?: AbortSignal;
  fetchImpl?: typeof fetch;
}

export class ObservationsApiError extends Error {
  readonly name = "ObservationsApiError";
  readonly isConflict: boolean;
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly current?: StudyResponse | ObservationsResponse,
    readonly fields?: Array<Record<string, unknown>>,
  ) {
    super(message);
    this.isConflict = status === 409 && code === "revision-conflict";
  }
}

function isAbortError(err: unknown): boolean {
  return typeof err === "object" && err !== null && "name" in err && (err as { name?: unknown }).name === "AbortError";
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

async function requestJson<T>(path: string, init: RequestInit, options: ObservationsFetchOptions = {}): Promise<T> {
  const fetcher = options.fetchImpl ?? fetch;
  let res: Response;
  try {
    res = await fetcher(`${API_BASE_URL}${path}`, { ...init, cache: "no-store", signal: options.signal });
  } catch (err) {
    if (isAbortError(err)) throw err;
    throw new ObservationsApiError("Observations service could not be reached.", 0, "network-error");
  }
  if (!res.ok) {
    let payload: unknown;
    try { payload = await res.json(); } catch { payload = undefined; }
    const detail = isRecord(payload) ? payload.detail : undefined;
    if (Array.isArray(detail)) {
      const fields = detail.filter(isRecord);
      const msg = fields.map((f) => (typeof f.msg === "string" ? f.msg : "Invalid field")).join("; ");
      throw new ObservationsApiError(msg || "Invalid observation input.", res.status, "validation-error", undefined, fields);
    }
    if (isRecord(detail)) {
      throw new ObservationsApiError(
        typeof detail.message === "string" ? detail.message : `Observations request failed (${res.status}).`,
        res.status,
        typeof detail.code === "string" ? detail.code : "request-failed",
        isRecord(detail.current) ? (detail.current as unknown as StudyResponse | ObservationsResponse) : undefined,
      );
    }
    throw new ObservationsApiError(
      typeof detail === "string" ? detail : `Observations request failed (${res.status}).`,
      res.status,
      "request-failed",
    );
  }
  return (await res.json()) as T;
}

const enc = encodeURIComponent;
const jsonInit = (method: "POST" | "PUT", body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export function listStudies(options?: ObservationsFetchOptions): Promise<StudySummary[]> {
  return requestJson("/api/observations/studies", { method: "GET" }, options);
}

export function getStudy(
  study: string,
  options: ObservationsFetchOptions & { includeHistory?: boolean } = {},
): Promise<StudyResponse> {
  return requestJson(`/api/observations/studies/${enc(study)}${options.includeHistory ? "?include_history=true" : ""}`, { method: "GET" }, options);
}

export function createDrawing(study: string, body: DrawingCreate, options?: ObservationsFetchOptions): Promise<DrawingMutationResponse> {
  return requestJson(`/api/observations/studies/${enc(study)}/drawings`, jsonInit("POST", body), options);
}

export function updateDrawing(
  study: string,
  drawingId: string,
  body: DrawingUpdate,
  options?: ObservationsFetchOptions,
): Promise<DrawingMutationResponse> {
  return requestJson(`/api/observations/studies/${enc(study)}/drawings/${enc(drawingId)}`, jsonInit("PUT", body), options);
}

export function deleteDrawing(
  study: string,
  drawingId: string,
  revision: number,
  options?: ObservationsFetchOptions,
): Promise<DrawingMutationResponse> {
  return requestJson(`/api/observations/studies/${enc(study)}/drawings/${enc(drawingId)}?revision=${enc(String(revision))}`, { method: "DELETE" }, options);
}

export function listObservations(
  params: { pillar?: ObservationPillar; kind?: ObservationKind } = {},
  options?: ObservationsFetchOptions,
): Promise<ObservationsResponse> {
  const qs = new URLSearchParams();
  if (params.pillar) qs.set("pillar", params.pillar);
  if (params.kind) qs.set("kind", params.kind);
  return requestJson(`/api/observations${qs.toString() ? `?${qs}` : ""}`, { method: "GET" }, options);
}

export function createObservation(body: ObservationCreate, options?: ObservationsFetchOptions): Promise<ObservationMutationResponse> {
  return requestJson("/api/observations", jsonInit("POST", body), options);
}

export function updateObservation(
  observationId: string,
  body: ObservationUpdate,
  options?: ObservationsFetchOptions,
): Promise<ObservationMutationResponse> {
  return requestJson(`/api/observations/${enc(observationId)}`, jsonInit("PUT", body), options);
}

export function uploadObservationPicture(
  observationId: string,
  revision: number,
  bytes: Blob | ArrayBuffer | Uint8Array,
  mime: PictureMime,
  options?: ObservationsFetchOptions,
): Promise<ObservationMutationResponse> {
  return requestJson(
    `/api/observations/${enc(observationId)}/picture?revision=${enc(String(revision))}`,
    { method: "PUT", headers: { "Content-Type": mime }, body: bytes as BodyInit },
    options,
  );
}

export function deleteObservation(
  observationId: string,
  revision: number,
  options?: ObservationsFetchOptions,
): Promise<ObservationMutationResponse> {
  return requestJson(`/api/observations/${enc(observationId)}?revision=${enc(String(revision))}`, { method: "DELETE" }, options);
}

export function observationPictureUrl(observationId: string): string {
  return `${API_BASE_URL}/api/observations/pictures/${enc(observationId)}`;
}
