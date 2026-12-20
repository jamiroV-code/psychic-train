"use client";

// Small multiples of the event-aligned view (UI spec 8.3; UI-38): the same cohort definition run for up to 9 pairs as a
// 3 x 3 grid, one `/timeline/study` call per pair, each panel with its own n, excluded counts and overlapping windows,
// on a shared y scale. No statistics are computed here; the panels place the served median and quartiles.
import { useEffect, useMemo, useState } from "react";

import { STUDY_DEFAULT, getTimelineStudy, type StudyOptions } from "@/lib/api/pair-trading/timeline";
import type { EventStudyResponse, TimelineQuery } from "@/lib/types/pair-trading/timeline";
import { pct } from "./footprint-copy";
import { studyErrorPhrase } from "./TimelineStudyView";

export const MAX_PANELS = 9;
const ALIGN_WORDS = { effective_at: "when they took effect", known_at: "when they became known", announced_at: "when they were announced" } as const;
const W = 220;
const H = 110;

export interface StudySmallMultiplesProps {
  pairs: readonly { long: string; short: string }[];
  query?: TimelineQuery;
  options?: StudyOptions;
  fetchStudy?: (q: TimelineQuery, opts: StudyOptions, signal?: AbortSignal) => Promise<EventStudyResponse>;
}

type Panel = { key: string; resp: EventStudyResponse | null; error: string | null };

function path(xs: number[], ys: (number | null)[], x: (t: number) => number, y: (v: number) => number): string {
  let d = "";
  let pen = false;
  ys.forEach((v, i) => {
    if (v === null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${x(xs[i]).toFixed(1)},${y(v).toFixed(1)}`;
    pen = true;
  });
  return d;
}

export function StudySmallMultiples({ pairs, query = {}, options = STUDY_DEFAULT, fetchStudy = getTimelineStudy }: StudySmallMultiplesProps) {
  const shown = useMemo(() => pairs.slice(0, MAX_PANELS), [pairs]);
  const key = shown.map((p) => `${p.long}/${p.short}`).join(",");
  const [panels, setPanels] = useState<Panel[]>([]);
  useEffect(() => {
    const ctl = new AbortController();
    setPanels(shown.map((p) => ({ key: `${p.long}/${p.short}`, resp: null, error: null })));
    shown.forEach((p, i) => {
      fetchStudy({ ...query, long: p.long, short: p.short }, options, ctl.signal)
        .then((resp) => { if (!ctl.signal.aborted) setPanels((cur) => cur.map((c, j) => (j === i ? { ...c, resp } : c))); })
        .catch((err: unknown) => {
          if (!ctl.signal.aborted) setPanels((cur) => cur.map((c, j) => (j === i ? { ...c, error: studyErrorPhrase(err) } : c)));
        });
    });
    return () => ctl.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key string carries the pairs
  }, [key, JSON.stringify(query), JSON.stringify(options), fetchStudy]);

  // One y scale for every panel: the served quartiles and medians of all loaded panels.
  const scale = useMemo(() => {
    const vals = panels.flatMap((p) => (p.resp ? [...p.resp.stats.q25, ...p.resp.stats.q75, ...p.resp.stats.median] : []))
      .filter((v): v is number => v !== null);
    const lo = Math.min(0, ...vals);
    const hi = Math.max(0, ...vals);
    return { lo, hi, span: hi - lo || 0.01 };
  }, [panels]);

  return (
    <div className="pt-tl-multiples" data-testid="pt-tl-multiples">
      <p className="pt-meta">
        The same cohort definition for each pair, one panel per pair, on one y scale ({pct(scale.lo)} to {pct(scale.hi)}).
        {" "}Events are lined up by {ALIGN_WORDS[options.align_by]}.
      </p>
      <div className="pt-tl-multiples__grid">
        {panels.map((p) => {
          const r = p.resp;
          const xs = r?.offsets_h ?? [];
          const x = (t: number) => 4 + ((t - xs[0]) / ((xs[xs.length - 1] ?? 1) - xs[0] || 1)) * (W - 8);
          const y = (v: number) => 4 + (1 - (v - scale.lo) / scale.span) * (H - 8);
          return (
            <figure key={p.key} className="pt-tl-multiples__panel" data-testid={`pt-tl-multiple-${p.key.replace("/", "-")}`}>
              <figcaption>
                <strong>{p.key.replace("/", " / ")}</strong>
                {r && (
                  <span className="pt-meta" data-testid={`pt-tl-multiple-header-${p.key.replace("/", "-")}`}>
                    {" "}n = {r.cohort.n} · excluded {r.cohort.excluded_total} · {r.cohort.overlapping_windows} overlapping
                  </span>
                )}
                {p.error && <span className="pt-meta"> unavailable: {p.error}</span>}
              </figcaption>
              {r && (
                <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${p.key}: n = ${r.cohort.n}`}>
                  <line x1={x(0)} x2={x(0)} y1={0} y2={H} className="pt-tl-study__t0" />
                  <path d={path(xs, r.stats.q75, x, y)} className="pt-tl-study__band-edge" />
                  <path d={path(xs, r.stats.q25, x, y)} className="pt-tl-study__band-edge" />
                  <path d={path(xs, r.stats.median, x, y)} className="pt-tl-study__median" />
                </svg>
              )}
            </figure>
          );
        })}
      </div>
    </div>
  );
}
