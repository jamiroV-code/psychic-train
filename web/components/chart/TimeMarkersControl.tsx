"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ChartMarkerApiError } from "@/lib/api/chart-markers";
import type { ChartMarkerCreate } from "@/lib/types/chart-markers";
import { useChartMarkers, useOptionalChartMarkers } from "./ChartMarkersProvider";

export function AddTimeMarkerButton({ symbol, title }: { symbol?: string; title?: string }) {
  const state = useOptionalChartMarkers();
  if (!state) return null;
  const { openDialog } = state;
  return <button type="button" className="time-markers__add" onClick={() => openDialog(title ?? symbol)} aria-label={`Add time marker${title ?? symbol ? ` for ${title ?? symbol}` : ""}`}>+ Time marker</button>;
}

/** Mount exactly once per provider, outside chart/data/editing gates. */
export function TimeMarkersControl() {
  const state = useChartMarkers();
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  const [wallTime, setWallTime] = useState("");
  const [zone, setZone] = useState<ChartMarkerCreate["zone"]>("Europe/Brussels");
  const [label, setLabel] = useState("");
  const [fold, setFold] = useState<0 | 1>();
  const [choiceInput, setChoiceInput] = useState<string | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);
  const inputIdentity = `${zone}/${wallTime}`;
  const choices = state.mutationError instanceof ChartMarkerApiError && choiceInput === inputIdentity ? state.mutationError.choices : undefined;
  useEffect(() => {
    const node = dialog.current;
    if (!node) return;
    if (state.open && !node.open) node.showModal();
    else if (!state.open && node.open) node.close();
  }, [state.open]);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    if (Array.from(label).length > 128) {
      setLocalError("Labels must contain at most 128 Unicode characters.");
      return;
    }
    setChoiceInput(inputIdentity);
    const saved = await state.create({ wall_time: wallTime, zone, ...(fold === undefined ? {} : { fold }), ...(label ? { label } : {}) });
    if (saved) { setWallTime(""); setLabel(""); setFold(undefined); setChoiceInput(null); }
  }
  return <section className="time-markers" aria-label="Global time markers">
    <button type="button" onClick={() => state.openDialog()}>Time markers ({state.collection?.markers.length ?? "…"})</button>
    {state.loading && <span role="status">Loading markers…</span>}
    {state.loadError && <span role="alert">{state.loadError.message} <button type="button" disabled={state.pending} onClick={() => void state.retry()}>Retry markers</button></span>}
    <dialog ref={dialog} className="time-markers__dialog" aria-labelledby={`${id}-title`} aria-describedby={`${id}-help`} onCancel={(event) => { event.preventDefault(); state.closeDialog(); }} onClose={state.closeDialog}>
      <header><h2 id={`${id}-title`}>Time markers</h2><button type="button" aria-label="Close time markers" onClick={state.closeDialog}>Close</button></header>
      <p id={`${id}-help`}>Saved globally across both boards. Exact instants remain saved outside the visible chart range. Maximum 128 markers; none are automatically removed.</p>
      {state.contextTitle && <p>Adding from: {state.contextTitle}</p>}
      {state.loadError && <p role="alert">{state.loadError.message} <button type="button" disabled={state.pending} onClick={() => void state.retry()}>Retry markers</button></p>}
      <form onSubmit={(event) => void submit(event)}>
        <label htmlFor={`${id}-time`}>Date and time</label>
        <input id={`${id}-time`} type="datetime-local" step="0.001" required value={wallTime} onChange={(event) => { setWallTime(event.target.value); setFold(undefined); setChoiceInput(null); }} aria-describedby={`${id}-precision`} />
        <small id={`${id}-precision`}>Seconds and milliseconds are supported; no rounding. Nonexistent Brussels times are rejected.</small>
        <label htmlFor={`${id}-zone`}>Time zone</label>
        <select id={`${id}-zone`} value={zone} onChange={(event) => { setZone(event.target.value as ChartMarkerCreate["zone"]); setFold(undefined); setChoiceInput(null); }}><option value="Europe/Brussels">Europe/Brussels</option><option value="UTC">UTC</option></select>
        <label htmlFor={`${id}-label`}>Label (optional, 128 characters)</label>
        <input id={`${id}-label`} value={label} onChange={(event) => setLabel(event.target.value)} />
        <small>{Array.from(label).length}/128</small>
        {choices && <fieldset><legend>This local time occurs twice. Choose the exact instant, then submit again.</legend>{choices.map((choice) => <label key={choice.fold}><input type="radio" name={`${id}-fold`} checked={fold === choice.fold} onChange={() => setFold(choice.fold)} />{choice.timestamp} (UTC{choice.offset_minutes >= 0 ? "+" : ""}{choice.offset_minutes / 60})</label>)}</fieldset>}
        {localError && <p role="alert">{localError}</p>}
        {state.mutationError && <p role="alert">{state.mutationError.message} Your draft is retained. Review the current list and explicitly submit again.</p>}
        <button type="submit" disabled={state.pending || !state.collection || state.collection.markers.length >= 128 || Boolean(choices && fold === undefined)}>{state.pending ? "Saving…" : "Add marker"}</button>
      </form>
      <h3>Saved markers ({state.collection?.markers.length ?? "not loaded"}/128)</h3>
      {state.collection?.markers.length === 0 && <p>No saved markers.</p>}
      <ul className="time-markers__list">{state.collection?.markers.map((marker) => <li key={marker.id}><div><time dateTime={marker.timestamp}>{marker.timestamp}</time><span>{marker.label ?? "Unlabelled marker"}</span></div><button type="button" disabled={state.pending} aria-label={`Delete marker ${marker.label ?? marker.timestamp}`} onClick={() => void state.remove(marker.id)}>Delete</button></li>)}</ul>
    </dialog>
  </section>;
}

