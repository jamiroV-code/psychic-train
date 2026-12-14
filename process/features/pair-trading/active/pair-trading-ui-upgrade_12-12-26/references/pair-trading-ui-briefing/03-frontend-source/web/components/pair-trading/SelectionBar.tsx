"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { usePairSelection } from "@/lib/pair-trading/selection";

/** The chosen long and short legs (URL state, shared by every view). Must render inside `<Suspense>`.
 *  A chosen leg shows the line identity the chart uses as a swatch beside its name; an empty leg a dashed rule. */
export function SelectionBar() {
  const { symbols } = useUniverse();
  const { selection, update } = usePairSelection(symbols);
  const pathname = usePathname();
  const query = useSearchParams().toString();
  return (
    <section aria-label="Legs" data-testid="pt-selection-bar" className="pt-legs">
      {(["long", "short"] as const).map((leg) => (
        <span key={leg} data-testid={`pt-${leg}-leg`} className="pt-leg">
          <span aria-hidden="true" className={`pt-leg__swatch pt-leg__swatch--${selection[leg] ? leg : "none"}`} />
          {leg === "long" ? "Long leg" : "Short leg"}: <strong>{selection[leg] ?? "none chosen"}</strong>
          {selection[leg] && (
            <button type="button" onClick={() => update({ [leg]: null })}>
              Clear
            </button>
          )}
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
