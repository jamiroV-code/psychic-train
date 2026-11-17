"use client";

import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { usePairSelection } from "@/lib/pair-trading/selection";

/** The chosen long and short legs (URL state, shared by every view). Must render inside `<Suspense>`. */
export function SelectionBar() {
  const { symbols } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  return (
    <section aria-label="Legs" data-testid="pt-selection-bar" style={{ display: "flex", gap: 16, margin: "8px 0" }}>
      {(["long", "short"] as const).map((leg) => (
        <span key={leg} data-testid={`pt-${leg}-leg`}>
          {leg === "long" ? "Long leg" : "Short leg"}: <strong>{selection[leg] ?? "none chosen"}</strong>
          {selection[leg] && (
            <button type="button" onClick={() => update({ [leg]: null })} style={{ marginLeft: 6 }}>
              Clear
            </button>
          )}
        </span>
      ))}
      {selection.notes.map((n) => (
        <span key={n} role="note" data-testid="pt-selection-note">
          {n}
        </span>
      ))}
    </section>
  );
}
