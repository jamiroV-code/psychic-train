"use client";

// The `/pair-trading` tab row and body (UI spec 4.2, 7.1; PT-UI-2a D-P2-2, D-P2-3). Built tabs only: Screen,
// Conditions, Headlines, Coverage (PT-UI-2c1; Pairs and Co-movement join in PT-UI-3). The tabs are links that keep
// every URL key (`aria-current="page"` on the open one). Only the open tab is mounted, so only its requests run;
// unmounting a tab aborts them. A `pt_tab` of a tab not built yet opens Screen with one neutral note, and the URL is
// left as it is. The market context bar sits above the row on one shared `/conditions` request (UI-47).
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import type { ReactNode } from "react";
import { useUniverse } from "@/components/pair-trading/coins/UniverseProvider";
import { ConditionsStrip } from "@/components/pair-trading/conditions/ConditionsStrip";
import { CoverageTab } from "@/components/pair-trading/coverage/CoverageTab";
import { useConditions } from "@/components/pair-trading/conditions/ConditionsProvider";
import { MarketSeriesPanel } from "@/components/pair-trading/conditions/MarketSeriesPanel";
import { HeadlinesPanel } from "@/components/pair-trading/headlines/HeadlinesLane";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { BlockFailed } from "@/components/pair-trading/shared/BlockState";
import { MarketContextBar } from "@/components/pair-trading/shared/MarketContextBar";
import { keepQueryTabHref } from "@/lib/pair-trading/links";
import { usePairSelection, type ParamSource } from "@/lib/pair-trading/selection";
import { parseViewParams, type Tab } from "@/lib/pair-trading/view-params";

export const BUILT_TABS: readonly { id: Tab; label: string }[] = [
  { id: "screen", label: "Screen" },
  { id: "conditions", label: "Conditions" },
  { id: "headlines", label: "Headlines" },
  { id: "coverage", label: "Coverage" },
];
const TAB_NAME: Record<Tab, string> = {
  screen: "Screen", pairs: "Pairs", "co-movement": "Co-movement", conditions: "Conditions", headlines: "Headlines",
  coverage: "Coverage",
};

/** The open tab: the URL's `pt_tab` when it is built, else Screen, with the note for a tab not built yet. */
export function openTab(params: ParamSource): { tab: Tab; note: string | null } {
  const { tab } = parseViewParams(params);
  if (BUILT_TABS.some((t) => t.id === tab)) return { tab, note: null };
  return { tab: "screen", note: `The ${TAB_NAME[tab]} tab is not built yet; showing Screen.` };
}

/** The context bar over the shared `/conditions` load: a skeleton line, one failed note, or the line. */
export function ContextBar() {
  const load = useConditions();
  const params = useSearchParams();
  const router = useRouter();
  if (!load) return null;
  const open = () => router.replace(keepQueryTabHref("conditions", params), { scroll: false });
  if (load.error && !load.data) {
    return (
      <div className="pt-context-bar pt-context-bar--failed">
        <BlockFailed block="Market context" error={load.error} at={load.failedAt ?? Date.now()} onRetry={load.retry}
                     testId="pt-context-bar-error" />
      </div>
    );
  }
  if (!load.data) return <p className="pt-context-bar pt-context-bar--loading" data-testid="pt-context-bar-loading" aria-busy="true">Market context loading…</p>;
  return (
    <div className="pt-context-row">
      <MarketContextBar data={load.data} onOpenConditions={open} />
      <AsofNotApplied />
    </div>
  );
}

export function ScreenTabs({ screen }: { screen: ReactNode }) {
  const params = useSearchParams();
  const { tab, note } = openTab(params);
  const { symbols } = useUniverse();
  const { selection } = usePairSelection(symbols);
  return (
    <>
      <ContextBar />
      <nav aria-label="Screen tabs" className="pt-viewtabs pt-screentabs" data-testid="pt-screen-tabs">
        {BUILT_TABS.map((t) => (
          <Link key={t.id} href={keepQueryTabHref(t.id, params)} data-testid={`pt-tab-${t.id}`}
                aria-current={t.id === tab ? "page" : undefined} scroll={false}>
            {t.label}
          </Link>
        ))}
      </nav>
      {note && <p className="pt-meta" role="status" data-testid="pt-tab-note">{note}</p>}
      <div data-testid={`pt-tabpanel-${tab}`} className="pt-tabpanel">
        {tab === "screen" && screen}
        {tab === "conditions" && (
          <>
            <ConditionsStrip withMarket />
            <MarketSeriesPanel />
          </>
        )}
        {tab === "headlines" && (
          <HeadlinesPanel long={selection.long ?? undefined} short={selection.short ?? undefined} />
        )}
        {tab === "coverage" && <CoverageTab />}
      </div>
    </>
  );
}
