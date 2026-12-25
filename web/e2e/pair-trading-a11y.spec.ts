/**
 * Bundle D Part 4 (Timetable Slice 7 + PT-UI-6) on the seeded stack: every Pair Trading view and state, both
 * palettes, at 1440 and 375 px.
 *   - axe with the U-A12 tags: no serious or critical issue (TT-64, UI-43);
 *   - 375 px: no horizontal page scroll (TT-63, UI-42); target size is axe's `target-size` rule (SC 2.5.8, 24 px);
 *     on a touch screen every control of the section is at least 44 px (the house rule, UI-42);
 *   - copy: no word of the three gate lists in any rendered string except user and source text (UI-44), and the
 *     study, journal and small-multiple copy avoids TT-62's study list;
 *   - reduced motion: the timeline states it and the inspector opens without a transition (TT-65);
 *   - on the Pair page no headline, unlock or supply-evidence list is rendered twice (UI-68).
 */
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "./test-base";
import type { Page } from "@playwright/test";
import { describeIssues, seriousIssues } from "./axe";

interface Facts { long: string; short: string; from: string; to: string }
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const manifest = (): any => JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8"));
const study = (): Facts => manifest().timeline.study;
const LEGS = "long=SHIB&short=PEPE";
const TL = () => { const t = manifest().timeline; return `long=${t.long}&short=${t.short}`; };

// Same lists as api/tests/pair_trading/no_verdict.py (VALUE_WORDS, COUNTDOWN_WORDS) and the co-movement words.
const VALUE_WORDS = [
  "sentiment", "score", "rank", "signal", "verdict", "rating", "confidence", "bullish", "bearish", "recommend",
  "suggest", "pick", "leader", "laggard", "outperform", "importance", "pressure", "overhang", "resilien",
  "aggressive", "passive", "buying", "selling", "dumping", "accumulation",
];
const COUNTDOWN_WORDS = ["days until", "days left", "day left", "countdown", "t-minus"];
const STUDY_WORDS = /\b(expected|likely|will|signal|edge|abnormal)\b/;
/** Opens the inspector from the keyboard, as `pair-trading-timeline.spec.ts` does: the roving mark, then Enter
 *  (at 375 px the first mark in the DOM can sit outside the drawn window). */
async function openInspector(page: Page): Promise<void> {
  const roving = page.locator('.pt-tl-marks [tabindex="0"]').first();
  await expect(roving).toBeAttached({ timeout: 45_000 });          // the lanes redraw after a filter
  await roving.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("pt-tl-inspector")).toBeVisible();
}

interface State {
  name: string;
  url: () => string;
  ready: (page: Page) => Promise<void>;
  study?: boolean;
}

async function settled(page: Page): Promise<void> {
  await expect(page.locator("main")).toBeVisible();
  await expect(page.locator("main [aria-busy='true']")).toHaveCount(0, { timeout: 60_000 });
}

const STATES: State[] = [
  { name: "screen", url: () => "/pair-trading", ready: async (p) => { await expect(p.getByTestId("pt-since-TRX")).toBeVisible(); } },
  ...(["pairs", "co-movement", "conditions", "headlines", "coverage"] as const).map((tab) => ({
    name: `tab-${tab}`, url: () => `/pair-trading?pt_tab=${tab}&${LEGS}`, ready: async () => {},
  })),
  {
    name: "screen-drawer", url: () => "/pair-trading",
    ready: async (p) => {
      await expect(p.getByTestId("pt-since-TRX")).toBeVisible();
      await p.getByTestId("pt-detail-POL").click();
      await expect(p.getByTestId("pt-coin-drawer")).toBeVisible();
    },
  },
  ...(["context", "activity", "supply", "headlines", "events"] as const).map((ev) => ({
    name: `pair-${ev}`, url: () => `/pair-trading/pair?${LEGS}&pt_ev=${ev}`, ready: async () => {},
  })),
  { name: "timeline", url: () => `/pair-trading/timeline?${TL()}`, ready: async (p) => { await expect(p.getByTestId("pt-tl-lanes")).toBeVisible(); } },
  {
    name: "timeline-inspector-filters", url: () => `/pair-trading/timeline?${TL()}`,
    ready: async (p) => {
      await expect(p.getByTestId("pt-tl-lanes")).toBeVisible();
      await p.getByRole("button", { name: "governance", exact: true }).click();      // a lane filter on
      await expect(p.getByTestId("pt-tl-lane-governance")).toHaveCount(0);
      await openInspector(p);
    },
  },
  {
    name: "timeline-study", study: true,
    url: () => { const f = study(); return `/pair-trading/timeline?long=${f.long}&short=${f.short}&tl_from=${f.from}&tl_to=${f.to}&tl_align=known_at&tl_mode=study`; },
    ready: async (p) => { await expect(p.getByTestId("pt-tl-study")).toBeVisible(); },
  },
  {
    name: "journal-open", study: true, url: () => `/pair-trading/timeline?${TL()}`,
    ready: async (p) => {
      await p.getByTestId("pt-journal").locator("summary").click();
      await p.getByTestId("pt-journal-new").click();
      await expect(p.getByTestId("pt-journal-entry").first()).toBeVisible();
    },
  },
  {
    name: "small-multiples", study: true, url: () => { const f = study(); return `/pair-trading?pt_tab=pairs&long=${f.long}&short=${f.short}&pt_set=LINK`; },
    ready: async (p) => {
      await p.getByTestId("pt-scan-multiples").locator("summary").click();
      await expect(p.locator(".pt-tl-multiples__panel svg").first()).toBeVisible({ timeout: 30_000 });
    },
  },
];

async function visibleText(page: Page): Promise<string> {
  return page.locator("body").evaluate((el) => {
    const copy = el.cloneNode(true) as HTMLElement;
    copy.querySelectorAll("[data-source-text], [data-user-text], script, style").forEach((n) => n.remove());
    return (copy.innerText ?? copy.textContent ?? "").toLowerCase();
  });
}

// Every state loads a page, its data and axe on the dev server: the default 30 s is too short under load.
test.describe.configure({ timeout: 120_000 });

for (const palette of ["paper", "dusk"] as const) for (const width of [1440, 375] as const) {
  test.describe(`${palette} ${width}px`, () => {
    test.use({ viewport: { width, height: width === 375 ? 812 : 900 } });
    test.beforeEach(async ({ page }) => {
      await page.addInitScript((p) => localStorage.setItem("justowling.palette", p), palette);
    });
    for (const s of STATES) {
      test(`${s.name}: axe clean${width === 375 ? ", no horizontal scroll" : ""}, gate words absent`, async ({ page }) => {
        await page.goto(s.url());
        await expect(page.locator("html")).toHaveAttribute("data-palette", palette, { timeout: 20_000 });
        await s.ready(page);
        await settled(page);
        const issues = await seriousIssues(page);
        expect(issues, describeIssues(issues)).toEqual([]);
        if (width === 375) {
          const over = await page.evaluate(() => {
            const w = document.documentElement.clientWidth;
            // Elements past the right edge that no ancestor clips or scrolls (those are what widen the page).
            const clipped = (e: HTMLElement) => {
              for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
                if (getComputedStyle(a).overflowX !== "visible") return true;
              }
              return false;
            };
            const wide = [...document.querySelectorAll<HTMLElement>("body *")]
              .filter((e) => e.getBoundingClientRect().right > w + 1 && getComputedStyle(e).position !== "fixed" && !clipped(e))
              .slice(0, 6).map((e) => `${e.tagName.toLowerCase()}[${e.dataset.testid ?? e.className}]`.slice(0, 90));
            return { scroll: document.documentElement.scrollWidth, width: w, wide };
          });
          expect(over.scroll, `wider than the page: ${over.wide.join(" | ")}`).toBeLessThanOrEqual(over.width);
        }
        const text = await visibleText(page);
        for (const w of [...VALUE_WORDS, ...COUNTDOWN_WORDS]) expect(text, `gate word "${w}"`).not.toContain(w);
        expect(text, "countdown phrase").not.toMatch(/\bin \d+ days?\b/);
        if (s.study) {
          const own = await page.locator("[data-testid='pt-tl-study'], [data-testid='pt-journal'], [data-testid='pt-tl-multiples']")
            .evaluateAll((els) => els.map((e) => {
              const c = e.cloneNode(true) as HTMLElement;
              c.querySelectorAll("[data-user-text], [data-source-text]").forEach((n) => n.remove());
              return c.textContent ?? "";
            }).join(" ").toLowerCase());
          expect(own).not.toMatch(STUDY_WORDS);
        }
        // Step 16 screenshots: one per view, state, palette and width (untracked, under e2e/artifacts).
        await page.screenshot({ path: path.join(__dirname, "artifacts", "bundle-d", `${palette}-${width}-${s.name}.png`) });
      });
    }
  });
}

test.describe("touch, motion and the Pair page", () => {
  test("on a touch screen every control of the section is at least 44 px (UI-42)", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 375, height: 812 }, hasTouch: true, isMobile: true });
    const page = await context.newPage();
    try {
      for (const url of ["/pair-trading", `/pair-trading/pair?${LEGS}`, `/pair-trading/timeline?${TL()}`]) {
        await page.goto(url);
        await settled(page);
        const small = await page.locator("main").evaluate((root) => [...root.querySelectorAll<HTMLElement>(
          "button, a[href], summary, select, input:not([type=hidden]), [role=tab], [role=button]",
        )].filter((e) => {
          const r = e.getBoundingClientRect();
          if (!r.width || !r.height || getComputedStyle(e).visibility === "hidden") return false;
          if (e.closest("p, li, td, dd") && e.tagName === "A" && !e.className) return false;   // inline text links (SC 2.5.8 exception)
          return Math.min(r.width, r.height) < 43.5;
        }).slice(0, 8).map((e) => `${e.tagName.toLowerCase()}[${e.dataset.testid ?? e.className}] ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`));
        expect(small, `${url}: ${small.join(", ")}`).toEqual([]);
      }
    } finally {
      await context.close();
    }
  });

  test("reduced motion: the timeline states it and the inspector opens with no transition (TT-65)", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.goto(`/pair-trading/timeline?${TL()}`);
    await expect(page.getByTestId("pt-timeline")).toHaveAttribute("data-motion", "reduced");
    await openInspector(page);
    const inspector = page.getByTestId("pt-tl-inspector");
    await expect(inspector).toBeVisible();
    const motion = await inspector.evaluate((el) => {
      const all = [el, ...el.querySelectorAll<HTMLElement>("*")].map((n) => getComputedStyle(n));
      return all.some((cs) => parseFloat(cs.transitionDuration) > 0.01 || parseFloat(cs.animationDuration) > 0.01);
    });
    expect(motion).toBe(false);
  });

  test("the Pair page renders each headline, unlock and supply-evidence list once (UI-68)", async ({ page }) => {
    for (const ev of ["context", "supply", "headlines", "events"] as const) {
      await page.goto(`/pair-trading/pair?${LEGS}&pt_ev=${ev}`);
      await settled(page);
      for (const side of ["long", "short"] as const) {
        for (const block of ["headlines", "unlocks", "supply"] as const) {
          expect(await page.locator(`#pt-leg-evidence-${side}-${block}`).count(), `${ev}: ${side} ${block}`).toBeLessThanOrEqual(1);
        }
      }
      const ids = await page.locator("main [id]").evaluateAll((els) => els.map((e) => e.id));
      const dup = ids.filter((id, i) => ids.indexOf(id) !== i);
      expect(dup, `duplicate ids on pt_ev=${ev}`).toEqual([]);
      // Every visible headline, unlock and supply-evidence list, by its rendered content: no two are the same list.
      const lists = await page.locator("main").evaluate((root) => {
        const rows = root.querySelectorAll<HTMLElement>("[data-testid='pt-headline-item'], [data-testid^='pt-supply-event-'], [data-testid^='pt-unlock-']");
        const parents = new Set<HTMLElement>();
        rows.forEach((r) => { if (r.offsetParent !== null && r.parentElement) parents.add(r.parentElement); });
        return [...parents].map((p) => (p.innerText ?? "").trim()).filter((t) => t.length > 0);
      });
      const twice = lists.filter((t, i) => lists.indexOf(t) !== i);
      expect(twice.map((t) => t.slice(0, 80)), `rendered twice on pt_ev=${ev}`).toEqual([]);
    }
  });
});
