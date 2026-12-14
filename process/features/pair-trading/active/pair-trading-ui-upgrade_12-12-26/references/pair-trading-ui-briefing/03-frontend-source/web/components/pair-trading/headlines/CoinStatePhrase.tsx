import { utc } from "@/components/pair-trading/headlines/RefreshControl";
import type { HeadlineCoinState } from "@/lib/types/pair-trading/headlines";

/** The named state of a coin with no items: never an empty list without a reason (REF 11.1). */
export function CoinStatePhrase({ symbol, state }: { symbol: string; state: HeadlineCoinState }) {
  let text: string;
  if (state.state === "cannot-be-collected") {
    text = `${symbol} cannot be collected: no tag rule can name it in a title.`;
  } else if (state.state === "source-unavailable") {
    text = `No source of this lane was available for ${symbol}`
      + (state.unavailable_sources.length ? ` (${state.unavailable_sources.join(", ")}).` : ".");
  } else {
    text = `No headlines for ${symbol} from ${utc(state.period_start)} to ${utc(state.period_end)}`
      + (state.healthy_sources.length ? `; sources read: ${state.healthy_sources.join(", ")}` : "")
      + (state.unavailable_sources.length ? `; not available: ${state.unavailable_sources.join(", ")}` : "") + ".";
  }
  return (
    <p className="pt-meta pt-headlines-state" data-testid="pt-headlines-coin-state" data-coin={symbol}
       data-state={state.state}>
      {text}
    </p>
  );
}
