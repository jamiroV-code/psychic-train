import { getJson } from "@/lib/api/pair-trading/client";
import type { CoMoveMatrixResponse, MatrixOrderName, PairScanQuery, PairScanResponse } from "@/lib/types/pair-trading/pairs";

/** GET /api/pair-trading/screen/pairs (PT-UI-3; UI spec 7.2): one page of the pair scan, sorted in Python. */
export function fetchPairScan(q: PairScanQuery, signal?: AbortSignal): Promise<PairScanResponse> {
  const p = new URLSearchParams({ set: q.set.join(","), tf: q.tf, z_l: String(q.zL), hedge: q.hedge, z_fit: q.zFit,
                                  sort: q.sort, dir: q.dir, page: String(q.page) });
  if (q.anchor) p.set("anchor", q.anchor);
  if (q.asof) p.set("asof", q.asof);
  return getJson<PairScanResponse>(`/api/pair-trading/screen/pairs?${p.toString().replace(/%2C/g, ",")}`, signal);
}

export interface MatrixQuery {
  cm: string;
  set: readonly string[];
  order: MatrixOrderName;
  diff: boolean;
  asof: string | null;
}

/** GET /api/pair-trading/screen/co-movement/matrix (PT-UI-3; UI spec 7.3): the coin × coin r table for one window. */
export function fetchMatrix(q: MatrixQuery, signal?: AbortSignal): Promise<CoMoveMatrixResponse> {
  const p = new URLSearchParams({ cm: q.cm, order: q.order });
  if (q.set.length) p.set("set", q.set.join(","));
  if (q.diff) p.set("diff", "true");
  if (q.asof) p.set("asof", q.asof);
  return getJson<CoMoveMatrixResponse>(`/api/pair-trading/screen/co-movement/matrix?${p.toString().replace(/%2C/g, ",")}`,
                                       signal);
}
