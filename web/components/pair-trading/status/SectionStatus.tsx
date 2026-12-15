"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { useUniverseOptional } from "@/components/pair-trading/coins/UniverseProvider";
import { BlockFailed, BlockLoading, toError } from "@/components/pair-trading/shared/BlockState";
import { CollectionStatus } from "@/components/pair-trading/status/CollectionStatus";
import { ValueCell } from "@/components/pair-trading/ValueCell";
import { reasonPhrase } from "@/lib/pair-trading/format-value-state";
import { fetchCollection as fetchCollectionDefault } from "@/lib/api/pair-trading/collection";
import { fetchSection } from "@/lib/api/pair-trading/universe";
import { SOURCE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { CollectionResponse } from "@/lib/types/pair-trading/collection";
import type { SectionResponse } from "@/lib/types/pair-trading/universe";

export interface SectionStatusProps {
  fetchData?: () => Promise<SectionResponse>;
  fetchCollection?: () => Promise<CollectionResponse>;
}

export interface SectionLoad {
  data: SectionResponse | null;
  failure: { error: Error; at: number } | null;
  retry: () => void;
}

/** Load order (UI spec 5.3): `/section` starts once the view's first request (the coin list) has settled. One
 *  request per page and retry; a late answer after unmount sets no state. `enabled` false makes no request. */
function useSectionLoad(fetchData: () => Promise<SectionResponse>, enabled = true): SectionLoad {
  const universe = useUniverseOptional();
  const ready = !universe || universe.data !== null || universe.error !== null;
  const [data, setData] = useState<SectionResponse | null>(null);
  const [failure, setFailure] = useState<{ error: Error; at: number } | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!ready || !enabled) return;
    let live = true;
    fetchData()
      .then((d) => {
        if (!live) return;
        setData(d);
        setFailure(null);
      })
      .catch((err: unknown) => live && setFailure({ error: toError(err), at: Date.now() }));
    return () => {
      live = false;
    };
  }, [fetchData, ready, attempt, enabled]);
  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return { data, failure, retry };
}

const SectionContext = createContext<SectionLoad | null>(null);

/** The shell's one `/section` response, shared by the section status and the headline count line (PT-UI-2a D-P2-7). */
export function useSection(): SectionLoad | null {
  return useContext(SectionContext);
}

export function SectionDataProvider({ children, fetchData = fetchSection }: {
  children: ReactNode; fetchData?: () => Promise<SectionResponse>;
}) {
  const load = useSectionLoad(fetchData);
  return <SectionContext.Provider value={load}>{children}</SectionContext.Provider>;
}

/** One line (UI spec 4.1): list count and date, identity registry, then the Sources and Collection disclosures.
 *  Reads the shell's shared `/section` load when there is one, else loads it itself; `/collection` loads only when
 *  its disclosure opens. */
export function SectionStatus({ fetchData = fetchSection, fetchCollection = fetchCollectionDefault }: SectionStatusProps) {
  const shared = useSection();
  const own = useSectionLoad(fetchData, shared === null);
  const { data, failure, retry } = shared ?? own;

  if (!data) {
    return (
      <section aria-label="Section status" data-testid="pt-section-status-pending" className="pt-status">
        {failure ? (
          <BlockFailed block="Section status" error={failure.error} at={failure.at} onRetry={retry} testId="pt-section-error" />
        ) : (
          <BlockLoading block="Section status" rows={1} testId="pt-section-status-loading" />
        )}
      </section>
    );
  }
  const asOf = data.universe_as_of;
  return (
    <section aria-label="Section status" data-testid="pt-section-status" className="pt-status pt-status-line">
      <span data-testid="pt-status-summary">
        <ValueCell value={data.eligible_count} testId="pt-count" />{" "}
        coins · list date <ValueCell value={asOf} testId="pt-list-date" />{" "}
        · identity registry {data.identity_status}
      </span>
      {failure && (
        <BlockFailed block="Section status" error={failure.error} at={failure.at} onRetry={retry} testId="pt-section-error" />
      )}
      <details>
        <summary>Sources ({data.sources.length})</summary>
        <div className="pt-table-scroll">
        <table data-testid="pt-status-table" className="pt-table">
          <thead>
            <tr>
              <th>Source</th>
              <th>Use</th>
              <th>State</th>
              <th>Last success</th>
              <th>Unavailable since</th>
              <th>Coins covered</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {data.sources.map((s) => (
              <tr key={s.source_id} data-testid={`pt-status-row-${s.source_id}`} data-state={s.state}>
                <td>{s.label}</td>
                <td>{s.family}</td>
                <td>{SOURCE_STATE_PHRASE[s.state]}</td>
                <td>{formatWhen(s.last_success_at)}</td>
                <td>{s.unavailable_since ? formatWhen(s.unavailable_since) : ""}</td>
                <td>
                  {s.covered} of {s.total}
                </td>
                <td data-testid={`pt-status-reason-${s.source_id}`} data-reason={s.reason ?? ""}>{reasonPhrase(s.reason)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </details>
      <CollectionStatus fetchData={fetchCollection} />
    </section>
  );
}
