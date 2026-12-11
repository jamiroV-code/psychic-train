import { VALUE_STATE_PHRASE, unavailableSince, valueReason } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";

/** A value with its state: the value when there is one (a carried value of a failed source adds "source unavailable
 *  since <date>"), otherwise the plain phrase for the missing state. */
export function ValueCell({ value, testId }: { value: Sourced<string | number>; testId?: string }) {
  const shown = value.value !== null ? String(value.value) : VALUE_STATE_PHRASE[value.state];
  const title = [valueReason(value.reason), value.prov ? `${value.prov.source_label}, ${value.prov.observed_at ?? "undated"}` : ""]
    .filter(Boolean)
    .join(" · ");
  return (
    <span data-testid={testId} data-state={value.state} title={title || undefined}>
      {shown}
      {value.value !== null && unavailableSince(value) ? (
        <span className="pt-muted"> ({unavailableSince(value)})</span>
      ) : null}
    </span>
  );
}
