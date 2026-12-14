"use client";

import type { ScreenState } from "@/components/pair-trading/screen/ScreenProvider";
import { NotLoaded } from "@/components/pair-trading/shared/BlockState";
import { VALUE_STATE_PHRASE, formatWhen, valueReason } from "@/lib/pair-trading/format-value-state";
import { fmtPct, isDrawn, lineKey, sinceNote, stateNote } from "@/lib/pair-trading/screen-lines";
import type { ScreenResponse } from "@/lib/types/pair-trading/screen";

/** Latest value since the anchor per symbol, from the server's two lists (sorting uses these numbers only). */
export function sinceAnchorValues(data: ScreenResponse | null): Map<string, number | null> {
  const out = new Map<string, number | null>();
  for (const r of [...(data?.list ?? []), ...(data?.own_start_list ?? [])]) out.set(r.symbol, r.change.value);
  return out;
}

/** The coin list's "Since anchor" cell with the per-coin show / hide toggle (SPEC outcome 11). */
export function SinceAnchorCell({ symbol, screen }: { symbol: string; screen: ScreenState }) {
  const data = screen.data;
  const line = data?.lines.find((l) => l.symbol === symbol);
  if (!data || !line) {
    return (
      <td data-testid={`pt-since-${symbol}`}>
        {screen.error ? <NotLoaded /> : "loading"}
      </td>
    );
  }
  const row = [...data.list, ...data.own_start_list].find((r) => r.symbol === symbol);
  const labels = new Map(data.sources.map((s) => [s.source_id, s.label]));
  const title = [
    line.source_id ? `${labels.get(line.source_id) ?? line.source_id} ${line.market ?? ""}`.trim() : "",
    line.quote && line.quote !== "USD" ? `${line.quote} → USD via ${labels.get(line.fx_source_id ?? "") ?? line.fx_source_id ?? "no conversion"}` : "",
    line.observed_at ? `newest bar closes ${formatWhen(line.observed_at)}` : "",
    line.unavailable_since ? `source unavailable since ${formatWhen(line.unavailable_since)}` : "",
    valueReason(line.reason),
  ].filter(Boolean).join(" · ");
  if (!isDrawn(line) || !row || row.change.value === null) {
    return (
      <td data-testid={`pt-since-${symbol}`} data-state={line.state} title={title || undefined}>
        {VALUE_STATE_PHRASE[line.state]}
      </td>
    );
  }
  const key = lineKey(line);
  const hidden = screen.hidden.has(key);
  return (
    <td data-testid={`pt-since-${symbol}`} data-state={line.state} title={title || undefined}>
      {fmtPct(row.change.value)}
      {line.own_start && <> (own start {line.own_start.date})</>}
      {(stateNote(line, data) || sinceNote(line, data))
        && <> ({[stateNote(line, data), sinceNote(line, data)].filter(Boolean).join(" ")})</>}{" "}
      <button type="button" aria-pressed={!hidden} data-testid={`pt-toggle-${symbol}`} onClick={() => screen.toggle(key)}>
        {hidden ? "show line" : "hide line"}
      </button>
    </td>
  );
}
