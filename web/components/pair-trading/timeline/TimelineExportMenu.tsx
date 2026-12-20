"use client";

// Research export menu (Timetable v2 Slice 6, frozen 5.6; Q12): three download links for the view's filters. The
// server builds the zip (bars, context, events, footprints, manifest with hashes and the lakehouse mapping); nothing
// is computed or stored here.
import { QuantHandoff } from "@/components/pair-trading/shared/QuantHandoff";
import { timelineExportUrl, type ExportFormat } from "@/lib/api/pair-trading/timeline";
import type { AlignBy, Orient, StudyPreset, TimelineQuery } from "@/lib/types/pair-trading/timeline";

const FORMATS: readonly { f: ExportFormat; label: string }[] = [
  { f: "csv", label: "CSV" }, { f: "json", label: "JSON" }, { f: "parquet", label: "Parquet" },
];

export interface TimelineExportMenuProps {
  query: TimelineQuery;
  tf: string;
  alignBy: AlignBy;
  orient: Orient;
  hedge: string;
  zFit: string;
  anchor: string | null;
  preset: StudyPreset;
}

export function TimelineExportMenu({ query, tf, alignBy, orient, hedge, zFit, anchor, preset }: TimelineExportMenuProps) {
  return (
    <details className="pt-tl-export" data-testid="pt-tl-export">
      <summary>Export this view</summary>
      <p className="pt-meta">
        A zip with bars, context lines, events, footprints and a manifest (file hashes, sources, column units).
        {query.asof ? " Only what was known at the chosen time is written." : ""} At most 50 MB.
      </p>
      <ul>
        {FORMATS.map(({ f, label }) => (
          <li key={f}>
            <a href={timelineExportUrl(query, f, { tf, align_by: alignBy, orient, hedge, z_fit: zFit, anchor, preset })}
               download data-testid={`pt-tl-export-${f}`}>{label}</a>
          </li>
        ))}
      </ul>
      <QuantHandoff seriesIds={[query.long, query.short].filter((s): s is string => Boolean(s))}
                    start={query.start ?? null} end={query.end ?? null} asof={query.asof ?? null} />
    </details>
  );
}
