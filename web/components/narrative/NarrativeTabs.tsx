"use client";

import { useEffect, useRef, useState } from "react";
import { BasketAttentionChart } from "@/components/narrative/BasketAttentionChart";
import { BasketTable } from "@/components/narrative/BasketTable";
import { DiscoveryTab } from "@/components/narrative/DiscoveryTab";
import { MindshareTab } from "@/components/narrative/MindshareTab";
import { NewCoinsPanel } from "@/components/narrative/NewCoinsPanel";
import { useLiveData } from "@/components/screener/LiveProvider";
import { fetchBasketAttention } from "@/lib/api/attention";
import type { AttentionResponse, AttentionWindow } from "@/lib/types/attention";
import type { DiscoveryResponse, DiscoveryWindow, MindshareV2Response, OnboardingResponse } from "@/lib/types/discovery";

export interface NarrativeTabsProps {
  fetchAttention?: (window: AttentionWindow) => Promise<AttentionResponse>;
  fetchDiscovery?: (window: DiscoveryWindow) => Promise<DiscoveryResponse>;
  fetchOnboarding?: () => Promise<OnboardingResponse>;
  fetchMindshare?: (days: number) => Promise<MindshareV2Response>;
}

type TabId = "baskets" | "discovery" | "onboarding" | "mindshare";

const TABS: readonly { id: TabId; label: string }[] = [
  { id: "baskets", label: "My baskets" },
  { id: "discovery", label: "Discovery" },
  { id: "onboarding", label: "New coins" },
  { id: "mindshare", label: "Mindshare" },
];

/** /narrative body: baskets, Discovery, read-only onboarding evidence and Mindshare v2. */
export function NarrativeTabs({ fetchAttention = fetchBasketAttention, fetchDiscovery, fetchOnboarding, fetchMindshare }: NarrativeTabsProps) {
  const [tab, setTab] = useState<TabId>("baskets");
  const [window, setWindow] = useState<AttentionWindow>(30);
  const [data, setData] = useState<AttentionResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const { dataVersion } = useLiveData();
  const prevRef = useRef<{ window: AttentionWindow; attempt: number } | null>(null);

  useEffect(() => {
    let cancelled = false;
    const keyChanged = !prevRef.current || prevRef.current.window !== window || prevRef.current.attempt !== attempt;
    prevRef.current = { window, attempt };
    if (keyChanged) setData(null);
    setError(null);
    fetchAttention(window)
      .then((d) => {
        if (!cancelled) setData(d);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      });
    return () => {
      cancelled = true;
    };
    // fetchAttention is a stable default or an injected test double.
  }, [window, attempt, dataVersion]);

  return (
    <div className="narrative-tabs">
      <div role="tablist" aria-label="Narrative" className="narrative-tabs__list">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            id={`narrative-tab-${t.id}`}
            aria-selected={tab === t.id}
            aria-controls={`narrative-panel-${t.id}`}
            data-testid={`narrative-tab-${t.id}`}
            className="narrative-tabs__tab"
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>
      {tab === "baskets" ? (
        <div role="tabpanel" id="narrative-panel-baskets" aria-labelledby="narrative-tab-baskets">
          <BasketAttentionChart data={data} window={window} onWindowChange={setWindow} error={error} onRetry={() => setAttempt((n) => n + 1)} />
          {data && <BasketTable baskets={data.baskets} />}
        </div>
      ) : tab === "discovery" ? (
        <div role="tabpanel" id="narrative-panel-discovery" aria-labelledby="narrative-tab-discovery">
          <DiscoveryTab fetchDiscovery={fetchDiscovery} />
        </div>
      ) : tab === "onboarding" ? (
        <div role="tabpanel" id="narrative-panel-onboarding" aria-labelledby="narrative-tab-onboarding">
          <NewCoinsPanel fetchOnboarding={fetchOnboarding} />
        </div>
      ) : (
        <div role="tabpanel" id="narrative-panel-mindshare" aria-labelledby="narrative-tab-mindshare">
          <MindshareTab fetchMindshare={fetchMindshare} />
        </div>
      )}
    </div>
  );
}
