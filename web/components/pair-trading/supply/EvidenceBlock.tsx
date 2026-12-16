import { valueReason } from "@/lib/pair-trading/format-value-state";
import { useEffect, useState } from "react";
import { fetchSupplyEvidence } from "@/lib/api/pair-trading/supply";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import type {
  BorrowSample,
  EvidenceState,
  NotBuiltFamily,
  SupplyEvidenceResponse,
  TreasuryHolding,
} from "@/lib/types/pair-trading/supply";

const CELL = { padding: "3px 10px", textAlign: "left" as const, borderBottom: "1px solid var(--sh-rule-soft)" };
const NUM = { ...CELL, textAlign: "right" as const, whiteSpace: "nowrap" as const };

const STATE_PHRASE: Record<EvidenceState, string> = {
  "ok": "",
  "stale": "older than the source's update interval",
  "not-covered": "not covered",
  "not-collected-yet": "not collected yet",
  "source-unavailable": "source unavailable",
  "not-approved": "source not approved for display",
};

const FAMILY_PHRASE: Record<NotBuiltFamily["family"], string> = {
  "staking": "staking",
  "exchange-balances": "exchange balances",
  "labelled-transfers": "labelled wallet transfers",
  "buyback-burn": "buyback and burn",
};

const ENTITY_PHRASE: Record<TreasuryHolding["entity"], string> = {
  companies: "Public companies",
  governments: "Governments",
};

const plain = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 4 });

function borrowText(b: BorrowSample): string {
  if (b.state === "source-unavailable") {
    return `${STATE_PHRASE[b.state]}${b.reason ? ` (${valueReason(b.reason)})` : ""} · ${
      b.last_good_date ? `last sample ${b.last_good_date}` : "no earlier sample"}`;
  }
  if (b.state !== "ok" && b.state !== "stale") {
    return `${STATE_PHRASE[b.state]}${b.sample_date ? ` (sample of ${b.sample_date})` : ""}`;
  }
  const rate = b.hourly_borrow_rate !== null ? `${b.hourly_borrow_rate.toPrecision(3)} per hour` : "not stated";
  const cap = b.per_account_borrow_cap !== null ? plain(b.per_account_borrow_cap) : "not stated";
  const lend = b.borrowable === null ? "not stated" : b.borrowable ? "yes" : "no";
  const stale = b.state === "stale" ? ` · ${STATE_PHRASE.stale}` : "";
  return `${rate} · ${b.cap_label}: ${cap} · borrowable: ${lend} · sample of ${b.sample_date}${stale}`;
}

/** Treasury holders as served: the first 10, then "Show all n" (UI spec 7.6; UI-67). */
export const TREASURY_FIRST = 10;

function TreasuryRows({ h }: { h: TreasuryHolding }) {
  const [all, setAll] = useState(false);
  const entries = all ? h.entries : h.entries.slice(0, TREASURY_FIRST);
  const head = `${ENTITY_PHRASE[h.entity]}, ${h.label}`;
  if (h.state !== "ok" && h.state !== "stale") {
    return (
      <p data-testid={`pt-evidence-treasury-${h.entity}`} data-state={h.state}>
        {head}: {STATE_PHRASE[h.state]}{h.fetched_at ? ` (checked ${h.fetched_at.slice(0, 10)})` : ""}
      </p>
    );
  }
  return (
    <div data-testid={`pt-evidence-treasury-${h.entity}`} data-state={h.state}>
      <p>
        {head}, fetched {h.fetched_at?.slice(0, 10)} (largest {h.page_limit} holders):{" "}
        {h.total_holdings !== null ? `${plain(h.total_holdings)} coins held in total` : "total not stated"}
        {h.state === "stale" ? ` · ${STATE_PHRASE.stale}` : ""}
      </p>
      {h.entries.length > 0 && (
        <div className="pt-table-scroll">
          <table className="pt-table" style={{ borderCollapse: "collapse" }}>
            <thead>
              <tr>
                <th style={CELL}>Holder</th>
                <th style={CELL}>Country</th>
                <th style={CELL}>Coins held</th>
                <th style={CELL}>% of total supply</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((e, i) => (
                <tr key={`${e.name}-${i}`}>
                  <td style={CELL} data-source-text="">{e.name}</td>
                  <td style={CELL}>{e.country ?? "not stated"}</td>
                  <td style={NUM}>{e.total_holdings !== null ? plain(e.total_holdings) : "not stated"}</td>
                  <td style={NUM}>
                    {e.percentage_of_total_supply !== null ? `${plain(e.percentage_of_total_supply)}%` : "not stated"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!all && h.entries.length > TREASURY_FIRST && (
        <button type="button" onClick={() => setAll(true)} data-testid={`pt-evidence-treasury-all-${h.entity}`}>
          Show all {h.entries.length}
        </button>
      )}
    </div>
  );
}

export interface EvidenceBlockProps {
  symbol: string;
  fetchEvidence?: (symbol: string) => Promise<SupplyEvidenceResponse>;
  reloadKey?: number;
}

/** Supply evidence in the coin drawer (Phase 06 Stage 2b): the newest daily Bybit borrow sample, public treasury
 *  holdings via CoinGecko, and the families with no approved source. Plain numbers with dates; no chart, no scale. */
export function EvidenceBlock({ symbol, fetchEvidence = fetchSupplyEvidence, reloadKey = 0 }: EvidenceBlockProps) {
  const [data, setData] = useState<SupplyEvidenceResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let live = true;
    fetchEvidence(symbol).then((d) => {
      if (!live) return;
      setData(d);
      setFailure(null);
    }).catch((err: unknown) => {
      if (live) setFailure({ error: toError(err), at: Date.now() });
    });
    return () => {
      live = false;
    };
  }, [symbol, fetchEvidence, reloadKey, attempt]);

  return (
    <div data-testid="pt-evidence-block">
      <h5>Borrow and holdings</h5>
      {failure && (
        <BlockFailed block="Supply evidence" error={failure.error} at={failure.at} onRetry={() => setAttempt((n) => n + 1)}
                     shownLoadedAt={data?.generated_at ?? null} testId="pt-evidence-error" />
      )}
      {!data && !failure && <BlockLoading block="Supply evidence" rows={2} testId="pt-evidence-loading" />}
      {data && (
        <>
          {data.borrow.map((b) => (
            <p key={b.venue_id} data-testid={`pt-evidence-borrow-${b.venue_id}`} data-state={b.state}>
              {b.label}: {borrowText(b)}
            </p>
          ))}
          {data.treasury.map((h) => <TreasuryRows key={h.entity} h={h} />)}
          <p data-testid="pt-evidence-not-built">
            {data.not_built.map((f) => FAMILY_PHRASE[f.family]).join(", ")}: not built: no approved source
          </p>
        </>
      )}
    </div>
  );
}
