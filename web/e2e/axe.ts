/**
 * The one shared axe helper for the Pair Trading section (Bundle D step 13; UI-43, TT-64). Tags as U-A12: WCAG 2.0,
 * 2.1 and 2.2 at A and AA (2.2 AA carries target size, SC 2.5.8). Only serious and critical issues fail a check;
 * the message lists each one with its first nodes so a failure names what to fix.
 */
import AxeBuilder from "@axe-core/playwright";
import type { Page } from "@playwright/test";

export const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22a", "wcag22aa"] as const;

export interface AxeFinding { id: string; impact: string; help: string; nodes: string[] }

/** Serious and critical axe issues on the page as it stands (an empty list passes). */
export async function seriousIssues(page: Page): Promise<AxeFinding[]> {
  const result = await new AxeBuilder({ page }).withTags([...AXE_TAGS]).analyze();
  return result.violations
    .filter((v) => v.impact === "serious" || v.impact === "critical")
    .map((v) => ({
      id: v.id, impact: v.impact ?? "", help: v.help,
      nodes: v.nodes.slice(0, 4).map((n) => `${n.target.join(" ")} :: ${n.failureSummary?.split("\n").slice(0, 2).join(" ") ?? ""}`),
    }));
}

export function describeIssues(found: AxeFinding[]): string {
  return found.map((f) => `${f.impact} ${f.id}: ${f.help}\n  ${f.nodes.join("\n  ")}`).join("\n");
}
