"use client";

// Hand-off to the quant platform (UI spec 8.8): "Open in quant workspace" appears only when the Step 2 catalog answers
// 200 at load (feature detection, as `views.ts` adds a link only for a built view), so nothing points at something
// unbuilt. Until then the export is the hand-off: its manifest maps to the lakehouse's fields (frozen 4.6).
import { useEffect, useState } from "react";

export const CATALOG_PATH = "/api/catalog/series";

export interface QuantHandoffProps {
  seriesIds: readonly string[];
  start: string | null;
  end: string | null;
  asof: string | null;
  probe?: () => Promise<boolean>;
  apiBase?: string;
}

const API = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export function QuantHandoff({ seriesIds, start, end, asof, apiBase = API, probe }: QuantHandoffProps) {
  const [live, setLive] = useState(false);
  useEffect(() => {
    let on = true;
    (probe ?? (() => fetch(`${apiBase}${CATALOG_PATH}`).then((r) => r.ok, () => false)))()
      .then((ok) => { if (on) setLive(ok); });
    return () => { on = false; };
  }, [apiBase, probe]);
  if (!live) {
    return (
      <p className="pt-meta" data-testid="pt-quant-handoff">
        Hand-off to the quant platform: the export above (its manifest maps to the lakehouse fields).
      </p>
    );
  }
  const q = new URLSearchParams({ ids: seriesIds.join(",") });
  if (start) q.set("start", start);
  if (end) q.set("end", end);
  if (asof) q.set("asof", asof);
  return (
    <p className="pt-meta" data-testid="pt-quant-handoff">
      <a href={`${apiBase}${CATALOG_PATH}?${q.toString()}`} data-testid="pt-quant-open" target="_blank" rel="noreferrer noopener">
        Open in quant workspace
      </a>
    </p>
  );
}
