/**
 * Contrast audit, every route, measured in a real browser.
 *
 * Why this exists: /onchain shipped with every chain label, heading, filter
 * button and readout at about 1:1 contrast (#0b0b0b on the #0c0f14 shell) while
 * every unit test passed and the console was clean. Unit tests assert on
 * strings and structure; nothing asserted on what a person can actually read.
 * A later audit found more of the same — a muted-grey token below 4.5:1 on
 * every shell surface, series-blue label text on a dark card, a stray white bar
 * from a CSS system colour.
 *
 * This walks every visible text node on each route and measures its colour
 * against the background it is really painted on (the nearest ancestor with a
 * non-transparent background), not against what the source says.
 *
 * Scope, stated plainly:
 *  - TEXT must clear WCAG 4.5:1 (3:1 for large text). Asserted.
 *  - Legend GLYPHS (―, ▬, ▇, ●) are graphics, not text, and are NOT asserted.
 *    Their contrast on the analytical surface is measured separately from
 *    text. Do not treat visible names as a waiver for faint data marks.
 *  - Canvas contents are out of scope; a canvas has no text nodes. Whether a
 *    plot paints at all is asserted by the per-route specs.
 */
import type { Page } from "@playwright/test";
import { expect, test } from "./offline-fixture";
import { API_BASE_URL } from "./fixture-config";
import { createRouteInventory } from "./route-inventory";

interface Offender {
  ratio: number;
  need: number;
  color: string;
  background: string;
  count: number;
  sample: string;
  testid: string | null;
}

async function textContrastOffenders(page: Page): Promise<Offender[]> {
  return page.evaluate(() => {
    const parse = (s: string) => {
      const m = s.match(/rgba?\(([^)]+)\)/);
      if (!m) return null;
      const [r, g, b, a = 1] = m[1].split(",").map((x) => parseFloat(x));
      return { r, g, b, a };
    };
    type RGB = { r: number; g: number; b: number };
    const lin = (c: number) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    };
    const lum = ({ r, g, b }: RGB) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
    const ratio = (a: RGB, b: RGB) => {
      const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
      return (hi + 0.05) / (lo + 0.05);
    };
    const backgroundOf = (el: Element): RGB => {
      for (let n: Element | null = el; n; n = n.parentElement) {
        const c = parse(getComputedStyle(n).backgroundColor);
        if (c && c.a > 0.5) return c;
      }
      return { r: 255, g: 255, b: 255 };
    };

    const found = new Map<string, Offender>();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let t = walker.nextNode(); t; t = walker.nextNode()) {
      const text = (t.textContent ?? "").trim();
      if (!text) continue;
      // Legend glyphs are graphics, not text — see the header for why.
      if (/^[―▬▇●┄▲\s]+$/.test(text)) continue;
      const el = t.parentElement;
      if (!el || ["SCRIPT", "STYLE", "NOSCRIPT"].includes(el.tagName)) continue;
      const cs = getComputedStyle(el);
      if (cs.visibility === "hidden" || cs.display === "none" || parseFloat(cs.opacity) === 0) continue;
      const box = el.getBoundingClientRect();
      if (box.width === 0 || box.height === 0) continue;
      // Libraries measure labels in zero-sized clipped SVGs. Those glyphs are
      // not painted; below-fold text in ordinary containers is still checked.
      let clipped = false;
      for (let parent = el.parentElement; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        const bounds = parent.getBoundingClientRect();
        if ((bounds.width === 0 && /^(hidden|clip|auto|scroll)$/.test(style.overflowX)) ||
            (bounds.height === 0 && /^(hidden|clip|auto|scroll)$/.test(style.overflowY))) {
          clipped = true;
          break;
        }
      }
      if (clipped) continue;
      // SVG text is painted by `fill`; CSS `color` on it is just an inherited
      // value that nothing draws with. Measuring `color` there reads the shell's
      // near-white against the light plot and reports a phantom 1.15:1.
      const isSvg = el instanceof SVGElement;
      const fg = parse(isSvg ? cs.fill : cs.color);
      if (!fg) continue;

      const bg = backgroundOf(el);
      const size = parseFloat(cs.fontSize);
      const bold = parseInt(cs.fontWeight, 10) >= 700;
      const need = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;
      const cr = ratio(fg, bg);
      if (cr >= need) continue;

      const key = `${isSvg ? cs.fill : cs.color}|${bg.r},${bg.g},${bg.b}`;
      const existing = found.get(key);
      if (existing) {
        existing.count++;
      } else {
        found.set(key, {
          ratio: Math.round(cr * 100) / 100,
          need,
          color: isSvg ? cs.fill : cs.color,
          background: `rgb(${bg.r},${bg.g},${bg.b})`,
          count: 1,
          sample: text.slice(0, 40),
          testid: el.closest("[data-testid]")?.getAttribute("data-testid") ?? null,
        });
      }
    }
    return [...found.values()].sort((a, b) => a.ratio - b.ratio);
  });
}


async function svgStrokeContrastOffenders(page: Page): Promise<{ count: number; offenders: Offender[] }> {
  return page.evaluate(() => {
    const parse = (s: string) => {
      const m = s.match(/rgba?\(([^)]+)\)/);
      if (!m) return null;
      const [r, g, b, a = 1] = m[1].split(",").map((x) => parseFloat(x));
      return { r, g, b, a };
    };
    type RGB = { r: number; g: number; b: number };
    const lin = (c: number) => {
      const v = c / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    };
    const lum = ({ r, g, b }: RGB) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
    const ratio = (a: RGB, b: RGB) => {
      const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
      return (hi + 0.05) / (lo + 0.05);
    };
    const backgroundOf = (el: Element): RGB => {
      for (let n: Element | null = el; n; n = n.parentElement) {
        const c = parse(getComputedStyle(n).backgroundColor);
        if (c && c.a > 0.5) return c;
      }
      return { r: 255, g: 255, b: 255 };
    };

    const paths = Array.from(document.querySelectorAll("path[data-price-path]"));
    const offenders: Offender[] = [];
    for (const el of paths) {
      const cs = getComputedStyle(el);
      const fg = parse(cs.stroke);
      if (!fg) continue;
      const bg = backgroundOf(el);
      const cr = ratio(fg, bg);
      if (cr < 3) {
        offenders.push({
          ratio: Math.round(cr * 100) / 100,
          need: 3,
          color: cs.stroke,
          background: `rgb(${bg.r},${bg.g},${bg.b})`,
          count: 1,
          sample: el.getAttribute("data-series-key") ?? "path",
          testid: el.closest("[data-testid]")?.getAttribute("data-testid") ?? null,
        });
      }
    }
    return { count: paths.length, offenders };
  });
}


for (const palette of ["paper", "dusk"] as const) {
  for (const route of createRouteInventory()) {
    test(`${route.name} (${palette}): all text is legible against what it is painted on`, async ({ page }) => {
      await page.addInitScript((mode) => localStorage.setItem("justowling.palette", mode), palette);
      const targetPath = route.resolvePath ? route.resolvePath() : route.path;
      await page.goto(targetPath);
      if (route.ready) await page.waitForSelector(route.ready, { timeout: 30_000 });
      await page.evaluate(() => document.fonts.ready);
      await page.evaluate(() => new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));

      const offenders = await textContrastOffenders(page);
      expect(
        offenders,
        `${targetPath} (${palette}) has text below its contrast requirement:\n${JSON.stringify(offenders, null, 2)}`
      ).toEqual([]);

      if (route.name === "screener" || route.name === "equities") {
        const strokeAudit = await svgStrokeContrastOffenders(page);
        expect(strokeAudit.count, `${targetPath} (${palette}) should render SVG data-price-path strokes`).toBeGreaterThan(0);
        expect(
          strokeAudit.offenders,
          `${targetPath} (${palette}) has SVG strokes below 3:1 contrast:\n${JSON.stringify(strokeAudit.offenders, null, 2)}`
        ).toEqual([]);

        const plotGround = await page.locator('[data-board-surface="comparison"] .analytic-plot').first().evaluate((el) => getComputedStyle(el).getPropertyValue("--an-bg").trim());
        expect(plotGround).toBe(palette === "dusk" ? "#1d1b18" : "#fffdf8");
      }

      if (palette === "dusk" && (route.name === "regime" || route.name === "narrative")) {
        const unrelatedGround = await page.evaluate(() => {
          const surface = document.querySelector(".analytic-panel, .analytic-plot") ?? document.documentElement;
          return getComputedStyle(surface).getPropertyValue("--an-bg").trim();
        });
        expect(unrelatedGround).toBe("#fffdf8");
      }
    });
  }
}

test("narrative with baskets and rows: all text is legible against what it is painted on", async ({ page, request }) => {
  const api = API_BASE_URL;
  await request.delete(`${api}/api/layout/crypto`);
  try {
    await request.post(`${api}/api/watchlist`, { data: { symbol: "BTC" } });
    const current = await (await request.get(`${api}/api/layout/crypto`)).json();
    const main = current.groups[0];
    await request.post(`${api}/api/layout/crypto`, {
      data: {
        revision: current.revision,
        groups: [{ ...main, coins: main.coins.filter((c: string) => c !== "BTC") }, { id: "majors", name: "Majors", coins: ["BTC"] }],
        hidden_lines: current.hidden_lines,
      },
    });
    const series = Array.from({ length: 10 }, (_, k) => ({ date: `2026-10-${String(k + 1).padStart(2, "0")}`, value: 40 + k * 2 }));
    const src = (source: string, raw: number | null) => ({ source, raw, ratio: raw === null ? null : 1, rank: raw === null ? null : 1, state: raw === null ? "unavailable" : "ok" });
    const basket = {
      id: "majors", name: "Majors", score: 72.4, change: 12.5, breadth: 0.8, coverage: "covers 1 of 1", series, status: "ok", reason: "", universe_size: 1,
      coins: [{ symbol: "BTC", score: 80.2, sources_used: 1, sources_total: 2, sources: [src("trends", 61), src("wiki", null)] }],
    };
    await page.route("**/baskets/attention*", (route) =>
      route.fulfill({ json: { window: 30, as_of: "2026-10-16", membership_as_of: "2026-10-10", baskets: [basket] } }),
    );
    await page.goto("/narrative");
    await page.waitForSelector('[data-testid="attention-row-majors"]', { timeout: 30_000 });
    await page.getByRole("button", { name: "Majors" }).last().click();
    await page.waitForSelector('[data-testid="attention-coins-majors"]');
    await page.waitForTimeout(1_500);
    const offenders = await textContrastOffenders(page);
    expect(offenders, `/narrative (rows) has text below its contrast requirement:\n${JSON.stringify(offenders, null, 2)}`).toEqual([]);
  } finally {
    await request.delete(`${api}/api/layout/crypto`);
  }
});
