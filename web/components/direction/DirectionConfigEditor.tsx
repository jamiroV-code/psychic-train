"use client";

import { useRef, useState, type FormEvent } from "react";
import type { DirectionConfig, DirectionInputConfig, DirectionLane, DirectionSnapshot } from "@/lib/types/direction";

const LANES: DirectionLane[] = ["cycle", "htf", "mtf", "ltf"];
interface DraftInput { id: string; lane: DirectionLane; source_id: string; contribute: boolean; weight: string; suggestions: boolean; lower: string; upper: string; higher_is_positive: boolean }

export function DirectionConfigEditor({ snapshot, busy, onSave, onCancel }: {
  snapshot: DirectionSnapshot; busy: boolean;
  onSave: (revision: string, config: DirectionConfig) => Promise<boolean>; onCancel: () => void;
}) {
  const [baseRevision] = useState(snapshot.revision);
  const nextInput = useRef(0);
  const [name, setName] = useState(snapshot.config?.name ?? "");
  const [rows, setRows] = useState<DraftInput[]>(() => (snapshot.config?.inputs ?? []).map(i => ({
    id: i.id, lane: i.lane, source_id: i.source_id, contribute: i.contribute, weight: String(i.weight),
    suggestions: i.suggestion !== null, lower: i.suggestion ? String(i.suggestion.lower) : "",
    upper: i.suggestion ? String(i.suggestion.upper) : "", higher_is_positive: i.suggestion?.higher_is_positive ?? true,
  })));
  const [boundaries, setBoundaries] = useState<Record<DirectionLane, string>>(() => Object.fromEntries(LANES.map(l => [l, snapshot.config ? String(snapshot.config.boundaries[l]) : ""])) as Record<DirectionLane, string>);
  const [influence, setInfluence] = useState<Record<string, string>>(() => Object.fromEntries(LANES.slice(1).map(l => [l, snapshot.config ? String(snapshot.config.cycle_influence[l as "htf" | "mtf" | "ltf"]) : ""])));
  const [validation, setValidation] = useState("");
  function change(id: string, patch: Partial<DraftInput>) { setRows(current => current.map(r => r.id === id ? { ...r, ...patch } : r)); }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setValidation("");
    if (rows.some(r => r.suggestions && Number(r.lower) >= Number(r.upper))) { setValidation("Every lower suggestion threshold must be below its upper threshold."); return; }
    if (new Set(rows.map(r => `${r.lane}:${r.source_id}`)).size !== rows.length) { setValidation("Count each source only once in a lane."); return; }
    const inputs: DirectionInputConfig[] = rows.map(r => ({ id: r.id, lane: r.lane, source_id: r.source_id, contribute: r.contribute,
      weight: Number(r.weight), suggestion: r.suggestions ? { lower: Number(r.lower), upper: Number(r.upper), higher_is_positive: r.higher_is_positive } : null }));
    const config: DirectionConfig = { name, inputs,
      boundaries: Object.fromEntries(LANES.map(l => [l, Number(boundaries[l])])) as DirectionConfig["boundaries"],
      cycle_influence: Object.fromEntries(LANES.slice(1).map(l => [l, Number(influence[l])])) as DirectionConfig["cycle_influence"] };
    if (await onSave(baseRevision, config)) onCancel();
  }
  return <form className="direction-editor" aria-label="Direction model configuration" onSubmit={event => void submit(event)}>
    <div className="direction-section-head"><div><p className="eyebrow">Your rulebook</p><h3>Configure the direction model</h3></div><button type="button" onClick={onCancel} disabled={busy}>Close editor</button></div>
    <p>No preset market model is installed. These are your explicit rules, not predicted returns. Saving a configuration does not accept any input reading.</p>
    {snapshot.revision !== baseRevision && <p role="alert">The saved model changed while this editor was open. Your draft is preserved, but cannot overwrite it. Close and reopen to review the current configuration.</p>}
    <fieldset disabled={busy}>
      <label>Model name<input value={name} onChange={e => setName(e.target.value)} required maxLength={100} /></label>
      <div className="direction-input-editor">
        {rows.map((row, index) => <fieldset className="direction-input-rule" key={row.id}>
          <legend>Input {index + 1}</legend>
          <div className="direction-form-grid">
            <label>Temporal lane<select value={row.lane} onChange={e => change(row.id, { lane: e.target.value as DirectionLane, source_id: "" })}>{LANES.map(l => <option key={l} value={l}>{l.toUpperCase()}</option>)}</select></label>
            <label>Real source<select required value={row.source_id} onChange={e => change(row.id, { source_id: e.target.value })}><option value="">Choose a cached observation</option>{snapshot.catalogue.filter(s => s.lanes.includes(row.lane)).map(s => <option key={s.id} value={s.id}>{s.label} · {s.period_label} · {s.status}</option>)}</select></label>
            <label>Weight<input type="number" min="0.000001" max="1000" step="any" required value={row.weight} onChange={e => change(row.id, { weight: e.target.value })} /></label>
          </div>
          <div className="direction-actions"><label className="direction-check"><input type="checkbox" checked={row.contribute} onChange={e => change(row.id, { contribute: e.target.checked })} />Contributes to its lane</label><label className="direction-check"><input type="checkbox" checked={row.suggestions} onChange={e => change(row.id, { suggestions: e.target.checked })} />Enable threshold suggestions</label><button type="button" onClick={() => setRows(current => current.filter(r => r.id !== row.id))}>Remove input {index + 1}</button></div>
          {row.suggestions && <div className="direction-form-grid">
            <label>Lower threshold<input type="number" step="any" required value={row.lower} onChange={e => change(row.id, { lower: e.target.value })} /></label>
            <label>Upper threshold<input type="number" step="any" required value={row.upper} onChange={e => change(row.id, { upper: e.target.value })} /></label>
            <label>Interpretation<select value={String(row.higher_is_positive)} onChange={e => change(row.id, { higher_is_positive: e.target.value === "true" })}><option value="true">Higher is positive</option><option value="false">Lower is positive</option></select></label>
            <p>Below lower: negative. Above upper: positive. Both boundaries and the interval between: neutral. Reverse these signs when lower is positive.</p>
          </div>}
        </fieldset>)}
      </div>
      <button type="button" onClick={() => setRows(current => [...current, { id: `input-${Date.now().toString(36)}-${++nextInput.current}`, lane: "ltf", source_id: "", contribute: true, weight: "", suggestions: false, lower: "", upper: "", higher_is_positive: true }])} disabled={rows.length >= 32}>Add source input</button>
      <h4>Decision boundaries</h4><p>A weighted input balance is between −1 and +1. The positive boundary selects the positive state; its negative selects the negative state. The middle is neutral for horizons and unresolved for Cycle. These are rule balances, not confidence.</p>
      <div className="direction-form-grid">{LANES.map(lane => <label key={lane}>{lane.toUpperCase()} boundary<input type="number" required min="0.000001" max="1" step="any" value={boundaries[lane]} onChange={e => setBoundaries(current => ({ ...current, [lane]: e.target.value }))} /></label>)}</div>
      <h4>Cycle context</h4><p>Horizon result = clamp(own weighted balance + Cycle direction × influence, −1, +1). Bull adds; Bear subtracts. Set influence to 0 explicitly to exclude Cycle context from that horizon. Perp never changes these results.</p>
      <div className="direction-form-grid">{LANES.slice(1).map(lane => <label key={lane}>{lane.toUpperCase()} Cycle influence<input type="number" required min="0" max="1" step="any" value={influence[lane]} onChange={e => setInfluence(current => ({ ...current, [lane]: e.target.value }))} /></label>)}</div>
      <p>Saving creates an immutable version. Changing a source or suggestion rule clears that input’s current confirmation; the old record remains in history. Weight/context changes recompute from still-bound confirmed inputs under the new version.</p>
      {validation && <p role="alert">{validation}</p>}
      <button type="submit" disabled={snapshot.revision !== baseRevision}>Save model configuration</button>
    </fieldset>
  </form>;
}
