/**
 * No visible text of the Pair Trading section lies over other text, and no chart draws outside its frame, on every view
 * at a desktop, a tablet and a phone width. Added 19-12-26: the market line under its button, the chart legends over the
 * axis numbers and the Conditions lines across the side menu all passed a check of the page's width alone.
 */
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "./test-base";
import type { Page } from "@playwright/test";
import { expectContextBarFits } from "./context-bar-fit";

// Live mode (playwright.live.config.ts, 20-12-26): the same checks on the owner's running site with its real data,
// on the pair `PT_LIVE_LEGS` ("long=SOL&short=ETH") and in `PT_PALETTE` (paper or dusk).
const LIVE_LEGS = process.env.PT_LIVE_LEGS;
const LEGS = LIVE_LEGS ?? "long=FIL&short=POL";
/** A pair whose two legs have bars, so the ratio charts draw their lines (the seed's `two_quote` pair). */
const PRICED = LIVE_LEGS ?? (() => {
  const p = JSON.parse(fs.readFileSync(path.join(__dirname, ".pair-trading-manifest.json"), "utf-8")).pair.pairs.two_quote;
  return `long=${p.long}&short=${p.short}`;
})();
if (process.env.PT_PALETTE === "dusk") {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("justowling.palette", "dusk"));
  });
}
const VIEWS: [string, string, string][] = [
  ["Screen", `/pair-trading?${LEGS}`, "pt-coin-table"],
  ["Pairs", `/pair-trading?pt_tab=pairs&${LEGS}`, "pt-tabpanel-pairs"],
  ["Co-movement", `/pair-trading?pt_tab=co-movement&${LEGS}`, "pt-tabpanel-co-movement"],
  ["Conditions", `/pair-trading?pt_tab=conditions&${LEGS}`, "pt-market-series-btc-vs-average"],
  ["Headlines", `/pair-trading?pt_tab=headlines&${LEGS}`, "pt-tabpanel-headlines"],
  ["Coverage", `/pair-trading?pt_tab=coverage&${LEGS}`, "pt-tabpanel-coverage"],
  ["Pair", `/pair-trading/pair?${LEGS}`, "pt-context-bar"],
  ["Pair, priced legs", `/pair-trading/pair?${PRICED}`, "pt-ratio-inset"],
  ["Timeline", `/pair-trading/timeline?${LEGS}`, "pt-tl-l1-paths"],
  // 19-12-26: the by-eye check found flaws in views the list above did not open.
  ["Screen, co-movement with BTC", `/pair-trading?chart=co-movement&${LEGS}`, "pt-screen-controls"],
  ["Screen, column group 2", `/pair-trading?pt_cols=2&${LEGS}`, "pt-coin-table"],
  ["Screen, column group 3", `/pair-trading?pt_cols=3&${LEGS}`, "pt-coin-table"],
  ["Screen, column group 4", `/pair-trading?pt_cols=4&${LEGS}`, "pt-coin-table"],
  ["Pair, legs chart", `/pair-trading/pair?${PRICED}&pt_canvas=legs`, "pt-legs-chart"],
  ["Pair, spread z", `/pair-trading/pair?${PRICED}&pt_canvas=spread-z`, "pt-spread-canvas"],
  ["Pair, Activity", `/pair-trading/pair?${PRICED}&pt_ev=activity`, "pt-evidence-column"],
  ["Pair, Supply", `/pair-trading/pair?${PRICED}&pt_ev=supply`, "pt-ev-supply"],
  ["Pair, Headlines", `/pair-trading/pair?${PRICED}&pt_ev=headlines`, "pt-evidence-column"],
  ["Pair, Events", `/pair-trading/pair?${PRICED}&pt_ev=events`, "pt-events"],
  ["Timeline, event-aligned view", `/pair-trading/timeline?${LEGS}&tl_mode=study`, "pt-tl-study-header"],
];

/** Pairs of drawn texts that cover each other, as "a" over "b", and chart lines drawn outside their frame. */
async function flaws(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const root = document.querySelector(".pt-section") ?? document.body;
    type Box = { text: string; el: Element; l: number; t: number; r: number; b: number };
    const clip = (el: Element, q: DOMRect) => {
      let [l, t, r, b] = [q.left, q.top, q.right, q.bottom];
      for (let a: Element | null = el; a && a !== document.body; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (s.overflowX === "visible" && s.overflowY === "visible") continue;
        const z = a.getBoundingClientRect();
        [l, t, r, b] = [Math.max(l, z.left), Math.max(t, z.top), Math.min(r, z.right), Math.min(b, z.bottom)];
      }
      return { l, t, r, b };
    };
    const boxes: Box[] = [];
    const cut = new Set<string>();
    const scrolls = (el: Element) => {
      for (let a: Element | null = el; a && a !== document.body; a = a.parentElement) {
        if (/auto|scroll/.test(getComputedStyle(a).overflowX)) return true;
      }
      return false;
    };
    const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      const text = n.textContent?.trim() ?? "";
      const el = n.parentElement;
      if (!text || !el || el.closest(".visually-hidden,option,title,desc")) continue;
      if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      const range = document.createRange();
      range.selectNodeContents(n);
      for (const q of range.getClientRects()) {
        const c = clip(el, q);
        if (c.r - c.l >= 3 && c.b - c.t >= 4) boxes.push({ text: text.slice(0, 40), el, ...c });
        // Cut sideways by a box that does not scroll (19-12-26: the stacked unlock labels past the timetable's right
        // edge). A box that scrolls shows the rest on a swipe.
        if (c.r - c.l > 0 && (c.r < q.right - 2 || c.l > q.left + 2) && !scrolls(el)) cut.add(text.slice(0, 40));
        // Past the page's right edge (19-12-26: the Collection notes and two dropdowns on a phone).
        else if (q.right > document.documentElement.clientWidth + 1 && !scrolls(el)) cut.add(text.slice(0, 40));
      }
    }
    // A pinned table cell (position: sticky, on its own ground) covers the cells scrolled under it on purpose.
    const pinned = (el: Element) => !!el.closest("th, td") && getComputedStyle(el.closest("th, td")!).position === "sticky";
    const out = new Set<string>([...cut].map((t) => `"${t}" cut at the edge of its box`));
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const [a, b] = [boxes[i], boxes[j]];
        if (a.el !== b.el && Math.min(a.r, b.r) - Math.max(a.l, b.l) > 2 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 3
            && !pinned(a.el) && !pinned(b.el)) {
          out.add(`"${a.text}" over "${b.text}"`);
        }
      }
    }
    for (const path of root.querySelectorAll("svg path[data-line]")) {
      const frame = path.closest(".pt-plot-stage, .pt-tl-stage")?.getBoundingClientRect();
      if (!frame) continue;
      const c = clip(path, path.getBoundingClientRect());
      if (c.l < frame.left - 2 || c.r > frame.right + 2) out.add(`line ${path.getAttribute("data-line")} outside its frame`);
    }
    // A drawn line through text (19-12-26: the ratio line through its "anchor" label, a span bracket under its
    // words). Text on its own opaque ground covers the line on purpose and is left out.
    // A ground counts only between the text and the line: an element with its own background that does not also hold
    // the line's drawing (a card around both is no ground).
    const ground = (el: Element, svg: Element) => {
      for (let a: Element | null = el; a && a !== root; a = a.parentElement) {
        if (a.contains(svg)) return false;
        const c = getComputedStyle(a).backgroundColor;
        if (c && c !== "transparent" && !/rgba\(.*,\s*0\)$/.test(c)) return true;
      }
      return false;
    };
    const strokes = [...root.querySelectorAll<SVGGeometryElement>("svg path, svg polyline, svg line.pt-tl-today, svg line.pt-tl-scheduled")].filter((p) => {
      const s = getComputedStyle(p);
      return s.stroke !== "none" && s.visibility !== "hidden" && s.display !== "none" && parseFloat(s.strokeOpacity || "1") > 0
        && !p.closest("[class*='grid'], defs, symbol, marker, pattern");
    }).map((p) => { const b = p.getBoundingClientRect(); return { p, b, c: clip(p, b), m: p.getScreenCTM()?.inverse() ?? null }; });
    for (const t of boxes) {
      for (const { p, b, c, m } of strokes) {
        if (!m || b.right < t.l || b.left > t.r || b.bottom < t.t || b.top > t.b) continue;
        const svg = p.ownerSVGElement;
        if (!svg || ground(t.el, svg)) continue;
        const hit = [0.15, 0.35, 0.5, 0.65, 0.85].some((f) => {
          const [x, y] = [t.l + (t.r - t.l) * f, (t.t + t.b) / 2];
          // A part of the line its plot clips away (the L1 line before the window's start) is not drawn there.
          if (x < c.l || x > c.r || y < c.t || y > c.b) return false;
          return p.isPointInStroke(new DOMPoint(x, y).matrixTransform(m));
        });
        if (hit) { out.add(`line through "${t.text}"`); break; }
      }
    }
    // A word broken across two lines ("GOVERN / ANCE", 19-12-26 on a phone): each word's pieces share one line.
    const walk2 = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let n = walk2.nextNode(); n; n = walk2.nextNode()) {
      const el = n.parentElement;
      const text = n.textContent ?? "";
      if (!el || !text.trim() || el.closest(".visually-hidden,option,title,desc,svg")) continue;
      if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      for (const m of text.matchAll(/[A-Za-z]{4,}/g)) {
        const r = document.createRange();
        r.setStart(n, m.index);
        r.setEnd(n, m.index + m[0].length);
        const tops = new Set([...r.getClientRects()].filter((q) => q.width > 0).map((q) => Math.round(q.top)));
        if (tops.size > 1) { out.add(`"${m[0]}" broken mid-word`); break; }
      }
    }
    // Text shortened with "…" or cut by its box (19-12-26: a market-wide row name and the L1b label on a phone).
    for (const el of root.querySelectorAll<HTMLElement>("*")) {
      const s = getComputedStyle(el);
      if (s.textOverflow !== "ellipsis" && !(s.overflowY === "hidden" && el.classList.contains("pt-tl-row-label__name"))) continue;
      if (!el.textContent?.trim() || !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      if (el.closest(".visually-hidden, option, select")) continue;
      const name = el.classList.contains("pt-tl-row-label__name");       // a row name may use its whole row's height
      const room = name ? (el.parentElement?.clientHeight ?? 0) : el.clientHeight;
      if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > room + 1) out.add(`"${el.textContent.trim().slice(0, 40)}" cut`);
    }
    // A box that scrolls sideways says so (19-12-26: tables cut at the right edge with no hint).
    for (const box of root.querySelectorAll<HTMLElement>(".pt-table-scroll, .pt-pair-scroll, .pt-scroll-region, .pt-matrix-wrap")) {
      if (box.checkVisibility() && box.scrollWidth > box.clientWidth + 1 && !box.dataset.more) {
        out.add(`a wide box (${box.firstElementChild?.getAttribute("data-testid") ?? box.className}) without its "more columns" note`);
      }
    }
    // The open tab or pressed toggle looks different from the others (19-12-26: the Pair page's side tabs did not).
    const look = (el: Element) => { const c = getComputedStyle(el); return [c.backgroundColor, c.fontWeight, c.boxShadow, c.borderBottomColor, c.color].join("|"); };
    for (const on of root.querySelectorAll('[role="tab"][aria-selected="true"], [aria-pressed="true"]')) {
      const peer = [...(on.parentElement?.children ?? [])].find((x) => x !== on && x.tagName === on.tagName
        && (x.getAttribute("aria-selected") === "false" || x.getAttribute("aria-pressed") === "false"));
      if (peer && look(peer) === look(on)) out.add(`"${on.textContent?.trim().slice(0, 30)}" is selected but looks like the others`);
    }
    // The same words twice in one line (19-12-26: "· today's coin list · today's coin list" in a legend).
    for (const el of root.querySelectorAll<HTMLElement>("figcaption, p, li, .pt-meta, legend, caption")) {
      if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
      const parts = (el.innerText ?? "").split(/\s·\s|;\s/).map((x) => x.trim()).filter((x) => x.length >= 10);
      const dup = parts.find((x, i) => i > 0 && parts[i - 1] === x);         // side by side, not a list's repeats
      if (dup) out.add(`"${dup.slice(0, 40)}" printed twice`);
    }
    for (const c of root.querySelectorAll<HTMLElement>("select, input, button")) {
      if (!c.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) || scrolls(c)) continue;
      const b = clip(c, c.getBoundingClientRect());
      if (b.r > b.l && b.r > document.documentElement.clientWidth + 1) {
        out.add(`control "${(c.getAttribute("aria-label") ?? c.textContent ?? c.tagName).trim().slice(0, 30)}" past the page edge`);
      }
    }
    return [...out].slice(0, 20);
  });
}

for (const width of [1440, 1024, 375]) {
  test.describe(`${width} px`, () => {
    test.use({ viewport: { width, height: 900 } });
    for (const [name, href, ready] of VIEWS) {
      test(`${name}: no text over text or under a line, no text cut, no line outside its chart`, async ({ page }) => {
        await page.goto(href);
        await expect(page.getByTestId(ready)).toBeVisible({ timeout: 30_000 });   // a cold computed block may take up to the client's 30 s
        await page.waitForLoadState("networkidle");
        await expect.poll(() => flaws(page)).toEqual([]);
      });
    }
    test("Screen with Sources, Collection and the Scatter opened: no text over text, cut or under a line", async ({ page }) => {
      await page.goto(`/pair-trading?${LEGS}`);
      await expect(page.getByTestId("pt-coin-table")).toBeVisible();
      await page.getByTestId("pt-scatter-toggle").click();
      await expect(page.getByTestId("pt-scatter")).toBeVisible();
      await page.evaluate(() => document.querySelectorAll<HTMLDetailsElement>(".pt-section details:not(.chart-status)").forEach((d) => { d.open = true; }));
      await page.waitForLoadState("networkidle");
      await expect.poll(() => flaws(page)).toEqual([]);
    });
    test("no view prints a raw code (kebab-case of three parts or snake_case) instead of words", async ({ page }) => {
      test.setTimeout(240_000);
      const found: string[] = [];
      for (const [name, href, ready] of VIEWS) {
        await page.goto(href);
        await expect(page.getByTestId(ready)).toBeVisible({ timeout: 30_000 });   // a cold computed block may take up to the client's 30 s
        await page.waitForLoadState("networkidle");
        const codes = await page.evaluate(() => {
          const root = document.querySelector(".pt-section") ?? document.body;
          const out = new Set<string>();
          const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
          for (let n = w.nextNode(); n; n = w.nextNode()) {
            const el = n.parentElement;
            // [data-source-text] is text quoted as the source published it (headline and release titles, a venue's own
            // status words such as Kraken's "cancel-after-timeout"): a code there is the source's, not ours.
            if (!el || el.closest("code, a[href], [data-source-text], .visually-hidden, script, style")) continue;
            if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
            for (const m of (n.textContent ?? "").matchAll(/\b[a-z0-9]+(?:-[a-z0-9]+){2,}\b|\b[a-z]+_[a-z_0-9]+\b/g)) {
              if (!/^\d{4}-\d{2}-\d{2}/.test(m[0]) && m[0] !== "bit-for-bit") out.add(m[0]);
            }
          }
          return [...out];
        });
        for (const c of codes) found.push(`${name}: ${c}`);
      }
      expect(found).toEqual([]);
    });
    test("the Pair page's Leg context table shows every column without a sideways scroll", async ({ page }) => {
      await page.goto(`/pair-trading/pair?${LEGS}`);
      const box = page.getByTestId("pt-context").locator(".pt-table-scroll");
      await expect(box).toBeVisible();
      expect(await box.evaluate((el) => el.scrollWidth - el.clientWidth)).toBeLessThanOrEqual(1);
    });
    test("the Timeline's event list shows at least five whole rows at once", async ({ page }) => {
      await page.goto(`/pair-trading/timeline?${LEGS}`);
      const scroll = page.getByTestId("pt-tl-ledger-scroll");
      await expect(scroll).toBeVisible();
      const r = await scroll.evaluate((el) => {
        const box = el.getBoundingClientRect();
        const rows = [...el.querySelectorAll("tbody tr")];
        return { total: rows.length,
                 whole: rows.filter((tr) => { const b = tr.getBoundingClientRect(); return b.top >= box.top && b.bottom <= box.bottom; }).length };
      });
      expect(r.whole).toBeGreaterThanOrEqual(Math.min(5, r.total));
    });
    test("the market line shows every figure whole, none under its button", async ({ page }) => {
      await page.goto("/pair-trading");
      await expect(page.getByTestId("pt-context-bar")).toBeVisible();
      await expectContextBarFits(page);
    });
  });
}
