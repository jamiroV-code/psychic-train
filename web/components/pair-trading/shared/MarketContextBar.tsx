"use client";

// Market context bar (UI spec 6.14; P1-9): one read-only line, at most 32 px high (a figure that does not fit whole
// is left to the Conditions tab, never cut or covered), from the `/conditions` response the
// page already loads. BTC against its average, the share of coins above their own average, the return spread across
// coins, co-movement and volatility, each with its window, and the closed-code phrase where a value is missing. One
// neutral style for every value: nothing is coloured, marked or ordered by its value. Built here, mounted in PT-UI-2
// above the tabs and in PT-UI-4 on the Pair page (PLAN D-P1-7).
import type { ReactNode } from "react";
import { Num, pct, share } from "@/components/pair-trading/conditions/ConditionsStrip";
import type { ConditionsResponse, ConditionsWindow } from "@/lib/types/pair-trading/conditions";

const win = (w: ConditionsWindow) => `${w.bars} × ${w.interval}`;

function Fig({ name, window, children, id }: { name: string; window: string; children: ReactNode; id: string }) {
  return (
    <span className="pt-context-bar__fig" data-testid={`pt-context-${id}`}>
      <span className="pt-muted">{name}</span> {children} <span className="pt-muted">({window})</span>
    </span>
  );
}

export function MarketContextBar({ data, onOpenConditions }: {
  data: ConditionsResponse;
  /** Opens the Conditions tab with the selection kept. */
  onOpenConditions: () => void;
}) {
  const btc = data.btc_vs_average.find((b) => b.interval === data.tf) ?? data.btc_vs_average[0];
  const s = data.share_above_average;
  return (
    <p className="pt-context-bar" data-testid="pt-context-bar" aria-label="Market context">
      <span className="pt-context-bar__figs">
      {btc && (
        <Fig id="btc" name={`BTC vs ${btc.length}-bar average`} window={win(btc.window)}>
          <Num v={btc.distance_pct} fmt={pct} />
        </Fig>
      )}
      <Fig id="share" name={`coins above own ${s.length}-bar average`} window={win(s.window)}>
        <Num v={s.share} fmt={share} />
      </Fig>
      <Fig id="dispersion" name="return spread" window={win(data.return_dispersion.window)}>
        <Num v={data.return_dispersion.value} fmt={(x) => `${x.toFixed(2)} pp`} />
      </Fig>
      <Fig id="co-movement" name="co-movement" window={win(data.co_movement.window)}>
        <Num v={data.co_movement.value} fmt={(x) => x.toFixed(2)} />
      </Fig>
      <Fig id="volatility" name="volatility per bar, median" window={win(data.volatility.window)}>
        <Num v={data.volatility.universe_median} fmt={(x) => `${x.toFixed(3)}%`} />
      </Fig>
      </span>
      <button type="button" className="pt-context-bar__open" data-testid="pt-context-open" onClick={onOpenConditions}
              title="Every market figure, on the Conditions tab">
        Conditions
      </button>
    </p>
  );
}
