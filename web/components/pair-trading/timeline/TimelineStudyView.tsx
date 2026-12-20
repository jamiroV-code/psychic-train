"use client";

// Event-aligned view (Timetable v2 Slice 6, frozen 5.4; TT-56, TT-57, TT-62): `tl_mode=study` replaces the lanes with
// one chart of the cohort's paths, each rebased to 0 at its event's t0. Every number (paths, n, missing, median,
// quartiles, exclusions, overlap) is served by `/timeline/study`; this component only places them. The header always
// shows the exact n, the exclusions by code and the overlapping windows (Q11). No line continues past the newest
// closed bar: the server sends those offsets as missing.
import { useEffect, useMemo, useRef, useState } from "react";

import { STUDY_DEFAULT, getTimelineStudy, type StudyOptions } from "@/lib/api/pair-trading/timeline";
import { PairTradingFetchError } from "@/lib/api/pair-trading/client";
import type {
  AlignBy, EventStudyResponse, Orient, StudyPreset, StudySubject, TimelineQuery,
} from "@/lib/types/pair-trading/timeline";
import { ALIGN_LABEL, CODE_PHRASE, ORIENT_LABEL, PRESET_LABEL, SUBJECT_LABEL, pct, phraseOf } from "./footprint-copy";

const W = 720;
const H = 260;
const PAD = { l: 56, r: 12, t: 12, b: 28 };

export interface TimelineStudyViewProps {
  query: TimelineQuery;
  hasLegs: boolean;
  options: StudyOptions;
  onOptions: (next: Partial<StudyOptions>) => void;
  fetchStudy?: (q: TimelineQuery, opts: StudyOptions, signal?: AbortSignal) => Promise<EventStudyResponse>;
}

/** "n = 37 events · excluded 9 (known after alignment 3, …) · 12 overlapping windows · aligned by … · …". */
export function studyHeader(r: EventStudyResponse): string {
  const c = r.cohort;
  const ex = Object.entries(c.excluded).map(([code, k]) => `${phraseOf(code)} ${k}`).join(", ");
  const parts = [`n = ${c.n} event${c.n === 1 ? "" : "s"}`,
    ...(c.selected && c.selected > c.n + c.excluded_total
      ? [`the newest ${(c.n + c.excluded_total).toLocaleString("en-US")} of ${c.selected.toLocaleString("en-US")} selected events`]
      : []),
    `excluded ${c.excluded_total}${ex ? ` (${ex})` : ""}`,
    `${c.overlapping_windows} overlapping window${c.overlapping_windows === 1 ? "" : "s"}`,
    `aligned by ${ALIGN_LABEL[c.align_by]}`];
  if (c.subject === "pair") parts.push(ORIENT_LABEL[c.orient]);
  return parts.join(" · ");
}

function Seg<T extends string>({ label, value, options, labels, onPick, testId, disabled }: {
  label: string; value: T; options: readonly T[]; labels: Readonly<Record<T, string>>; onPick: (v: T) => void;
  testId: string; disabled?: (v: T) => boolean;
}) {
  return (
    <div role="group" aria-label={label} className="pt-tl-seg" data-testid={testId}>
      {options.map((o) => (
        <button key={o} type="button" aria-pressed={value === o} disabled={disabled?.(o)}
                data-testid={`${testId}-${o}`} onClick={() => onPick(o)}>
          {labels[o]}
        </button>
      ))}
    </div>
  );
}

/** Line segments through the non-null points (a missing offset breaks the line; nothing is drawn across it). */
function segments(xs: readonly number[], ys: readonly (number | null)[], x: (v: number) => number,
                  y: (v: number) => number): string {
  let d = "";
  let pen = false;
  ys.forEach((v, i) => {
    if (v === null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${x(xs[i]).toFixed(1)},${y(v).toFixed(1)}`;
    pen = true;
  });
  return d;
}

/** The refusal in words: a coded one by its frozen phrase, otherwise what failed, never the request URL. */
export function studyErrorPhrase(err: unknown): string {
  const msg = err instanceof Error ? err.message : String(err);
  if (msg.includes("cohort_too_large")) return `${phraseOf("cohort_too_large")} (dates, kinds or scope above)`;
  if (err instanceof PairTradingFetchError) {
    if (err.kind === "timeout") return `the server took longer than ${Math.round(err.timeoutMs / 1000)} s`;
    if (err.kind === "network") return "the server could not be reached";
    return err.detail && CODE_PHRASE[err.detail] ? CODE_PHRASE[err.detail] : `the server refused (${err.status})`;
  }
  return msg;
}

export function TimelineStudyView({ query, hasLegs, options, onOptions, fetchStudy = getTimelineStudy }: TimelineStudyViewProps) {
  const [resp, setResp] = useState<EventStudyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cursor, setCursor] = useState<number | null>(null);
  const svg = useRef<SVGSVGElement | null>(null);
  const opts = useMemo(() => ({ ...options, subject: hasLegs ? options.subject : "coin" as StudySubject }),
                       [options, hasLegs]);
  useEffect(() => {
    const ctl = new AbortController();
    fetchStudy(query, opts, ctl.signal)
      .then((r) => { if (!ctl.signal.aborted) { setResp(r); setError(null); } })
      .catch((err: unknown) => {
        if (ctl.signal.aborted) return;
        setError(studyErrorPhrase(err));
      });
    return () => ctl.abort();
  }, [query, opts, fetchStudy]);

  const geo = useMemo(() => {
    if (!resp) return null;
    const xs = resp.offsets_h;
    const vals: number[] = [];
    for (const arr of [resp.stats.q25, resp.stats.q75, resp.stats.median]) for (const v of arr) if (v !== null) vals.push(v);
    for (const p of resp.paths?.values ?? []) for (const v of p) if (v !== null) vals.push(v);
    const lo = vals.length ? Math.min(0, ...vals) : -0.01;
    const hi = vals.length ? Math.max(0, ...vals) : 0.01;
    const span = hi - lo || 0.01;
    const x = (t: number) => PAD.l + ((t - xs[0]) / (xs[xs.length - 1] - xs[0])) * (W - PAD.l - PAD.r);
    const y = (v: number) => PAD.t + (1 - (v - lo) / span) * (H - PAD.t - PAD.b);
    return { xs, lo, hi, x, y };
  }, [resp]);

  const band = useMemo(() => {
    if (!resp || !geo) return "";
    const { xs, x, y } = geo;
    const top: string[] = [];
    const bottom: string[] = [];
    let d = "";
    const flush = () => {
      if (top.length) d += `M${top.join("L")}L${bottom.reverse().join("L")}Z`;
      top.length = 0;
      bottom.length = 0;
    };
    xs.forEach((t, i) => {
      const a = resp.stats.q25[i];
      const b = resp.stats.q75[i];
      if (a === null || b === null) { flush(); return; }
      top.push(`${x(t).toFixed(1)},${y(b).toFixed(1)}`);
      bottom.push(`${x(t).toFixed(1)},${y(a).toFixed(1)}`);
    });
    flush();
    return d;
  }, [resp, geo]);

  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!geo || !svg.current) return;
    const box = svg.current.getBoundingClientRect();
    const px = ((e.clientX - box.left) / box.width) * W;
    let best = 0;
    geo.xs.forEach((t, i) => { if (Math.abs(geo.x(t) - px) < Math.abs(geo.x(geo.xs[best]) - px)) best = i; });
    setCursor(best);
  };

  const c = resp?.cohort;
  const readout = resp && cursor !== null ? (() => {
    const s = resp.stats;
    const missing = Object.entries(s.missing).filter(([, arr]) => arr[cursor] > 0)
      .map(([code, arr]) => `${phraseOf(code)} ${arr[cursor]}`).join(", ");
    const tau = resp.offsets_h[cursor];
    return s.median[cursor] === null
      ? `τ ${tau >= 0 ? "+" : ""}${tau} h · n ${s.n[cursor]} · ${phraseOf(s.below_min_reason)}${missing ? ` · missing: ${missing}` : ""}`
      : `τ ${tau >= 0 ? "+" : ""}${tau} h · n ${s.n[cursor]} · median ${pct(s.median[cursor])} · q25 ${pct(s.q25[cursor])} · q75 ${pct(s.q75[cursor])}${missing ? ` · missing: ${missing}` : ""}`;
  })() : null;

  return (
    <div className="pt-tl-study" data-testid="pt-tl-study">
      <div className="pt-tl-toolbar" role="toolbar" aria-label="Event-aligned view">
        <Seg label="Subject" testId="pt-tl-study-subject" value={opts.subject} options={["pair", "coin"] as const}
             labels={SUBJECT_LABEL} onPick={(v) => onOptions({ subject: v })} disabled={(v) => v === "pair" && !hasLegs} />
        <Seg label="Window" testId="pt-tl-study-preset" value={opts.preset} options={["24h_72h", "7d_14d", "14d_30d"] as const}
             labels={PRESET_LABEL} onPick={(v: StudyPreset) => onOptions({ preset: v })} />
        <Seg label="Aligned by" testId="pt-tl-study-align" value={opts.align_by}
             options={["effective_at", "known_at", "announced_at"] as const} labels={ALIGN_LABEL}
             onPick={(v: AlignBy) => onOptions({ align_by: v })} />
        {opts.subject === "pair" && (
          <Seg label="Orientation" testId="pt-tl-study-orient" value={opts.orient}
               options={["long_minus_short", "event_leg_minus_other"] as const} labels={ORIENT_LABEL}
               onPick={(v: Orient) => onOptions({ orient: v })} />
        )}
        <label className="pt-tl-chip">
          <input type="checkbox" checked={opts.include_day} data-testid="pt-tl-study-include-day"
                 onChange={(e) => onOptions({ include_day: e.target.checked })} /> Include day-precision events
        </label>
        <label className="pt-tl-chip">
          <input type="checkbox" checked={opts.known_after} data-testid="pt-tl-study-known-after"
                 onChange={(e) => onOptions({ known_after: e.target.checked })} /> Include events first seen after the alignment time
        </label>
      </div>
      {error && <p className="pt-meta" data-testid="pt-tl-study-error">Event view unavailable: {error}</p>}
      {!resp && !error && <p className="pt-meta">Loading the event view…</p>}
      {resp && c && geo && (
        <>
          <p className="pt-meta" data-testid="pt-tl-study-header">{studyHeader(resp)}</p>
          <p className="pt-meta" data-testid="pt-tl-study-method">
            Past changes of the {c.subject === "pair" ? "pair's log spread" : "event coin's log price"} from each event's
            alignment bar, {c.step_h} h steps; median and quartiles by linear interpolation where at least {resp.stats.min_n} paths
            have a value.
            {resp.paths_omitted ? " Paths hidden above 200; median and quartiles shown." : ""}
            {resp.headlines_stored_from ? ` Headline events first seen before ${resp.headlines_stored_from} are not stored.` : ""}
          </p>
          <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="pt-tl-study__chart" role="img" data-testid="pt-tl-study-chart"
               aria-label={`Event-aligned paths: ${studyHeader(resp)}`} onPointerMove={pick} onPointerLeave={() => setCursor(null)}>
            <line x1={geo.x(0)} x2={geo.x(0)} y1={PAD.t} y2={H - PAD.b} className="pt-tl-study__t0" />
            <line x1={PAD.l} x2={W - PAD.r} y1={geo.y(0)} y2={geo.y(0)} className="pt-tl-study__zero" />
            {resp.paths && resp.paths_offsets_h && (
              <g className="pt-tl-study__paths" data-testid="pt-tl-study-paths">
                {resp.paths.values.map((p, i) => (
                  <path key={resp.paths!.event_ids[i]} d={segments(resp.paths_offsets_h!, p, geo.x, geo.y)} />
                ))}
              </g>
            )}
            <path d={band} className="pt-tl-study__band" data-testid="pt-tl-study-band" />
            <path d={segments(geo.xs, resp.stats.median, geo.x, geo.y)} className="pt-tl-study__median"
                  data-testid="pt-tl-study-median" />
            {cursor !== null && <line x1={geo.x(geo.xs[cursor])} x2={geo.x(geo.xs[cursor])} y1={PAD.t} y2={H - PAD.b}
                                      className="pt-tl-study__cursor" />}
            <text x={PAD.l} y={H - 8} className="pt-tl-study__tick">{geo.xs[0]} h</text>
            <text x={geo.x(0)} y={H - 8} className="pt-tl-study__tick" textAnchor="middle">t0</text>
            <text x={W - PAD.r} y={H - 8} className="pt-tl-study__tick" textAnchor="end">+{geo.xs[geo.xs.length - 1]} h</text>
            <text x={4} y={geo.y(geo.hi) + 4} className="pt-tl-study__tick">{pct(geo.hi)}</text>
            <text x={4} y={geo.y(geo.lo)} className="pt-tl-study__tick">{pct(geo.lo)}</text>
          </svg>
          <p className="pt-meta" aria-live="polite" data-testid="pt-tl-study-readout">{readout ?? "Point at the chart to read one offset."}</p>
        </>
      )}
    </div>
  );
}

export { STUDY_DEFAULT };
