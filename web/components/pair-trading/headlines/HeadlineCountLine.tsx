"use client";

// The shell's one-line headline count (UI spec 4.1; PT-UI-2a D-P2-7): the number Python serves on `/section`
// (`headlines_24h`), printed as served. A failure reads its named state, never 0; while `/section` is loading or has
// failed the line is the plain link (the section status carries the failure note). The line links to the Headlines
// tab, and on the Pair page to the leg evidence's "Tagged headlines" blocks. No request of its own: it reads the
// shell's shared `/section` load. The count is live, so it carries the live-only note while `tl_asof` is set.
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { AsofNotApplied } from "@/components/pair-trading/shared/AsofNotApplied";
import { useSection } from "@/components/pair-trading/status/SectionStatus";
import { VALUE_STATE_PHRASE, formatWhen } from "@/lib/pair-trading/format-value-state";
import { VIEW_HREF, evidenceHeadlinesHref, linkState, tabHref } from "@/lib/pair-trading/links";
import type { HeadlineCount } from "@/lib/types/pair-trading/universe";

/** The line's words for a served count (without the trailing "›"). */
export function countText(c: HeadlineCount | null): string {
  if (!c) return "Headlines";
  const s = c.stored;
  if (s.state === "ok" && s.value !== null) {
    const lanes = c.lanes_collected < c.lanes_approved ? ` (${c.lanes_collected} of ${c.lanes_approved} lanes collected)` : "";
    return s.value === 0
      ? `Headlines: none stored in the last 24 h${lanes}`
      : `Headlines: ${s.value} stored in the last 24 h${lanes}`;
  }
  if (s.state === "source-unavailable") {
    return s.unavailable_since ? `Headlines: unavailable since ${formatWhen(s.unavailable_since)}` : "Headlines: unavailable";
  }
  return `Headlines: ${VALUE_STATE_PHRASE[s.state]}`;
}

export function HeadlineCountLine() {
  const section = useSection();
  const params = useSearchParams();
  const pathname = usePathname();
  const state = linkState(params);
  const href = pathname === VIEW_HREF.pair ? evidenceHeadlinesHref(state) : tabHref("headlines", state);
  return (
    <p className="pt-count-line" data-testid="pt-headline-count">
      <Link href={href} data-testid="pt-headline-count-link">{countText(section?.data?.headlines_24h ?? null)} ›</Link>
      <AsofNotApplied />
    </p>
  );
}
