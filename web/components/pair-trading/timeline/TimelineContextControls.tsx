"use client";

// Context controls before Slice 3's control deck (PLAN D2-9, D2-11): plain native controls above L1. The L1 series
// (`tl_ctx`) with disabled options stating why, the anchor (`tl_anchor`), the L1b channel or a stack of up to three
// (`tl_l1b`), the spread window, hedge and fit timing (`tl_z_l`, `tl_hedge`, `tl_z_fit`), the correlation and
// volatility-ratio window (`tl_c_l`) and "As known on" (`tl_asof`,
// a UTC date-time or live). Defaults are left out of the URL by the caller. Styling, Shift+A and the key map are
// Slice 3's.
import { useEffect, useState } from "react";
import { L1B_KEYS, L1_KEYS, LEG_KEYS, type CWindow, type ContextKey, type Hedge, type ZFit, type ZWindow } from "@/lib/types/pair-trading/timeline-context";

export interface ContextSettings {
  ctx: ContextKey;
  l1b: ContextKey[];
  anchor: string | null;
  zL: ZWindow;
  cL: CWindow;
  hedge: Hedge;
  zFit: ZFit;
  asof: string | null;
}

export const CONTEXT_NAME: Readonly<Record<ContextKey, string>> = {
  "pair-ratio": "pair ratio (anchor = 100)",
  "leg-changes": "leg changes since the anchor",
  "spread-standardized": "standardised spread",
  "btc-vs-average": "BTC vs its 200-day average",
  "share-above-average": "share of coins above their 200-day average",
  corr: "correlation",
  "vol-ratio": "volatility ratio",
  "volume-relative": "volume vs the 20 days before",
  "hedge-ratio": "hedge ratio β",
};
const MAX_STACK = 3;

/** `YYYY-MM-DDTHH:MM` (a datetime-local value read as UTC) -> `YYYY-MM-DDTHH:MM:00Z`; null when malformed. */
export function utcInstant(local: string): string | null {
  return /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(local) && !Number.isNaN(Date.parse(`${local}:00Z`)) ? `${local}:00Z` : null;
}

export function TimelineContextControls({ settings, hasLegs, anchorShown, onChange }: {
  settings: ContextSettings; hasLegs: boolean; anchorShown: string | null; onChange: (next: Partial<ContextSettings>) => void;
}) {
  const [anchorText, setAnchorText] = useState(settings.anchor ?? "");
  const [asofText, setAsofText] = useState(settings.asof ? settings.asof.slice(0, 16) : "");
  useEffect(() => setAnchorText(settings.anchor ?? ""), [settings.anchor]);
  useEffect(() => setAsofText(settings.asof ? settings.asof.slice(0, 16) : ""), [settings.asof]);
  const why = (k: ContextKey) => (!hasLegs && LEG_KEYS.includes(k) ? " (choose both legs)" : "");
  const toggleStrip = (k: ContextKey) => {
    const on = settings.l1b.includes(k);
    if (on && settings.l1b.length === 1) return;
    const next = on ? settings.l1b.filter((x) => x !== k) : [...settings.l1b, k].slice(-MAX_STACK);
    onChange({ l1b: L1B_KEYS.filter((x) => next.includes(x)) });
  };
  return (
    <div className="pt-tl-ctx-controls" role="group" aria-label="Context layers" data-testid="pt-tl-ctx-controls">
      <label>
        L1 series{" "}
        <select data-testid="pt-tl-ctx-series" value={settings.ctx} onChange={(e) => onChange({ ctx: e.target.value as ContextKey })}>
          {L1_KEYS.map((k) => (
            <option key={k} value={k} disabled={Boolean(why(k))}>{CONTEXT_NAME[k]}{why(k)}</option>
          ))}
        </select>
      </label>
      <form className="pt-tl-ctx-anchor" onSubmit={(e) => {
        e.preventDefault();
        onChange({ anchor: anchorText.trim() || null });
      }}>
        <label>
          Anchor{" "}
          <input data-testid="pt-tl-ctx-anchor" value={anchorText} placeholder="month" size={18}
                 aria-describedby="pt-tl-ctx-anchor-shown" onChange={(e) => setAnchorText(e.target.value)} />
        </label>
        <button type="submit">Set</button>
        <span id="pt-tl-ctx-anchor-shown" className="pt-muted" data-testid="pt-tl-ctx-anchor-shown">
          {anchorShown ? ` t0 = 100 at ${anchorShown.slice(0, 16).replace("T", " ")} UTC` : ""}
        </span>
      </form>
      <fieldset className="pt-tl-ctx-strip">
        <legend>L1b (one, or up to three stacked)</legend>
        {L1B_KEYS.map((k) => (
          <label key={k}>
            <input type="checkbox" data-testid={`pt-tl-ctx-l1b-${k}`} checked={settings.l1b.includes(k)} disabled={!hasLegs}
                   onChange={() => toggleStrip(k)} />
            {CONTEXT_NAME[k]}
          </label>
        ))}
      </fieldset>
      <label>
        Spread window{" "}
        <select data-testid="pt-tl-ctx-zl" value={settings.zL} onChange={(e) => onChange({ zL: Number(e.target.value) as ZWindow })}>
          {[20, 60, 90].map((d) => <option key={d} value={d}>{d} days</option>)}
        </select>
      </label>
      <label>
        Correlation and volatility-ratio window{" "}
        <select data-testid="pt-tl-ctx-cl" value={settings.cL} onChange={(e) => onChange({ cL: Number(e.target.value) as CWindow })}>
          {[20, 60].map((d) => <option key={d} value={d}>{d} days</option>)}
        </select>
      </label>
      <label>
        Hedge{" "}
        <select data-testid="pt-tl-ctx-hedge" value={settings.hedge} onChange={(e) => onChange({ hedge: e.target.value as Hedge })}>
          <option value="unit">unit (β = 1)</option>
          <option value="ols">rolling OLS</option>
        </select>
      </label>
      <label>
        Fit{" "}
        <select data-testid="pt-tl-ctx-zfit" value={settings.zFit} onChange={(e) => onChange({ zFit: e.target.value as ZFit })}>
          <option value="same">same window (includes the bar)</option>
          <option value="prior">prior window</option>
        </select>
      </label>
      <form className="pt-tl-ctx-asof" onSubmit={(e) => {
        e.preventDefault();
        onChange({ asof: utcInstant(asofText) });
      }}>
        <label>
          As known on (UTC){" "}
          <input type="datetime-local" data-testid="pt-tl-ctx-asof" value={asofText} onChange={(e) => setAsofText(e.target.value)} />
        </label>
        <button type="submit" data-testid="pt-tl-ctx-asof-set">Set</button>
        <button type="button" data-testid="pt-tl-ctx-live" disabled={!settings.asof} onClick={() => onChange({ asof: null })}>Live</button>
      </form>
    </div>
  );
}
