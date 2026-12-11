import { VALUE_STATE_PHRASE, formatWhen, valueReason } from "@/lib/pair-trading/format-value-state";
import type { Sourced } from "@/lib/types/pair-trading/common";

/** One figure: its formatted value, or the plain phrase of its missing state; reason, unit, source and time in the
 *  title. Never a bare 0 for a missing value. */
export function Figure({ value, format, testId }: {
  value: Sourced<number>; format: (v: number) => string; testId?: string;
}) {
  const shown = value.value !== null ? format(value.value) : VALUE_STATE_PHRASE[value.state];
  const p = value.prov;
  const title = [valueReason(value.reason), p?.unit ?? "", p ? `${p.source_label}, ${formatWhen(p.observed_at)}` : "",
                 value.unavailable_since ? `unavailable since ${formatWhen(value.unavailable_since)}` : ""]
    .filter(Boolean).join(" · ");
  return (
    <span data-testid={testId} data-state={value.state} title={title || undefined}
          className={value.value === null ? "pt-muted" : undefined}>
      {shown}
    </span>
  );
}
