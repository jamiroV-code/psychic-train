"use client";

import { useEffect, useState } from "react";
import { CollectionStatus, reasonPhrase } from "@/components/pair-trading/status/CollectionStatus";
import { fetchCollection as fetchCollectionDefault } from "@/lib/api/pair-trading/collection";
import { fetchSection } from "@/lib/api/pair-trading/universe";
import { SOURCE_STATE_PHRASE, VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import type { CollectionResponse } from "@/lib/types/pair-trading/collection";
import type { SectionResponse } from "@/lib/types/pair-trading/universe";

export interface SectionStatusProps {
  fetchData?: () => Promise<SectionResponse>;
  fetchCollection?: () => Promise<CollectionResponse>;
}

/** List count and date, then one row per source with its state and dates (`/section`). */
export function SectionStatus({ fetchData = fetchSection, fetchCollection = fetchCollectionDefault }: SectionStatusProps) {
  const [data, setData] = useState<SectionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchData()
      .then(setData)
      .catch((err: unknown) => setError(err instanceof Error ? err.message : String(err)));
  }, [fetchData]);

  if (error) return <p data-testid="pt-section-error">Section status could not be loaded: {error}</p>;
  if (!data) return <p>Loading section status…</p>;
  const asOf = data.universe_as_of;
  return (
    <section aria-label="Section status" data-testid="pt-section-status" className="pt-status">
      <p>
        <span data-testid="pt-count" data-state={data.eligible_count.state}>
          {data.eligible_count.value ?? VALUE_STATE_PHRASE[data.eligible_count.state]}
        </span>{" "}
        coins · list date{" "}
        <span data-testid="pt-list-date" data-state={asOf.state}>
          {asOf.value ?? VALUE_STATE_PHRASE[asOf.state]}
        </span>{" "}
        · identity registry {data.identity_status}
      </p>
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
