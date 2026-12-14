"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { LegEdge, legEdgeClass } from "@/components/pair-trading/shared/LegEdge";
import { useKeyBinding } from "@/components/pair-trading/shared/SectionKeys";
import { usePairSelection } from "@/lib/pair-trading/selection";

/** The chosen long and short legs (URL state, shared by every view). Must render inside `<Suspense>`.
 *  Each chosen leg sits on its tint with its edge (UI spec 4.1, 5.1): continuous for long, dashed for short, so the
 *  leg reads without colour; an empty leg shows a dashed rule. `⇄` and the `x` key swap the legs, through
 *  `selection.ts` only. The bar is a leg surface (`data-board-surface`), so Dusk gives the legs their Dusk inks. */
export function SelectionBar() {
  const { symbols } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const canSwap = selection.long !== null || selection.short !== null;
  const swap = () => update({ long: selection.short, short: selection.long });
  useKeyBinding(canSwap ? { keys: "x", label: "Swap the long and short legs", run: swap } : null);
  return (
    <section aria-label="Legs" data-testid="pt-selection-bar" className="pt-legs" data-board-surface="comparison">
      {(["long", "short"] as const).map((leg, i) => (
        <span key={leg} className="pt-legs__slot">
          {i === 1 && (
            <button type="button" className="pt-swap" data-testid="pt-swap-legs" disabled={!canSwap} onClick={swap}
                    aria-label="Swap the long and short legs">
              ⇄
            </button>
          )}
          <span data-testid={`pt-${leg}-leg`}
                className={`pt-leg ${selection[leg] ? `pt-leg--${leg} ${legEdgeClass(leg)}` : ""}`}>
            <LegEdge leg={selection[leg] ? leg : null} />
            {leg === "long" ? "Long leg" : "Short leg"}: <strong>{selection[leg] ?? "none chosen"}</strong>
            {selection[leg] && (
              <button type="button" onClick={() => update({ [leg]: null })}>
                Clear
              </button>
            )}
          </span>
        </span>
      ))}
      {pathname === "/pair-trading" && selection.long && selection.short && (
        <Link href={`/pair-trading/pair?${query}`} data-testid="pt-open-pair">Open in Pair view</Link>
      )}
      {selection.notes.map((n) => (
        <span key={n} role="note" data-testid="pt-selection-note" className="pt-meta">
          {n}
        </span>
      ))}
    </section>
  );
}
