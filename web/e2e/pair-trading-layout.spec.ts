/**
 * No visible text of the Pair Trading section lies over other text, and no chart draws outside its frame, on every view
 * at a desktop, a tablet and a phone width. Added 19-12-26: the market line under its button, the chart legends over the
 * axis numbers and the Conditions lines across the side menu all passed a check of the page's width alone.
 */
import { expect, test, type Page } from "@playwright/test";
import { expectContextBarFits } from "./context-bar-fit";

const LEGS = "long=FIL&short=POL";
const VIEWS: [string, string, string][] = [
  ["Screen", `/pair-trading?${LEGS}`, "pt-coin-table"],
  ["Pairs", `/pair-trading?pt_tab=pairs&${LEGS}`, "pt-tabpanel-pairs"],
  ["Co-movement", `/pair-trading?pt_tab=co-movement&${LEGS}`, "pt-tabpanel-co-movement"],
  ["Conditions", `/pair-trading?pt_tab=conditions&${LEGS}`, "pt-market-series-btc-vs-average"],
  ["Headlines", `/pair-trading?pt_tab=headlines&${LEGS}`, "pt-tabpanel-headlines"],
  ["Coverage", `/pair-trading?pt_tab=coverage&${LEGS}`, "pt-tabpanel-coverage"],
  ["Pair", `/pair-trading/pair?${LEGS}`, "pt-context-bar"],
  ["Timeline", `/pair-trading/timeline?${LEGS}`, "pt-tl-l1-paths"],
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
      }
    }
    const out = new Set<string>();
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const [a, b] = [boxes[i], boxes[j]];
        if (a.el !== b.el && Math.min(a.r, b.r) - Math.max(a.l, b.l) > 2 && Math.min(a.b, b.b) - Math.max(a.t, b.t) > 3) {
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
    return [...out].slice(0, 20);
  });
}

for (const width of [1440, 1024, 375]) {
  test.describe(`${width} px`, () => {
    test.use({ viewport: { width, height: 900 } });
    for (const [name, href, ready] of VIEWS) {
      test(`${name}: no text over text, no text cut, no line outside its chart`, async ({ page }) => {
        await page.goto(href);
        await expect(page.getByTestId(ready)).toBeVisible();
        await page.waitForLoadState("networkidle");
        await expect.poll(() => flaws(page)).toEqual([]);
      });
    }
    test("the market line shows every figure whole, none under its button", async ({ page }) => {
      await page.goto("/pair-trading");
      await expect(page.getByTestId("pt-context-bar")).toBeVisible();
      await expectContextBarFits(page);
    });
  });
}
