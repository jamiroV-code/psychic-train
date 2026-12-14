// UI-1: every token pair of UI spec 5.1 and every matrix step of 5.2 meets its stated contrast in both themes, read
// from the stylesheets themselves (WCAG 2.x relative luminance). globals.css gains no token; pair-trading.css defines
// only --pt-tint-long and --pt-tint-short.
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { MATRIX_INK, MATRIX_RAMP, cellPaint } from "@/components/pair-trading/shared/MatrixCanvas";
import { blocks, definedTokens, paletteTokens } from "./css-tokens";

const GLOBALS = readFileSync(path.resolve(__dirname, "../../../app/globals.css"), "utf-8");
const SECTION = readFileSync(path.resolve(__dirname, "../../../app/pair-trading/pair-trading.css"), "utf-8");

function lum(hex: string): number {
  const h = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(h.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const site = paletteTokens(GLOBALS);
const plotDusk = { ...site.dusk, ...blocks(GLOBALS, /:root\[data-palette="dusk"\]\s+\[data-board-surface="comparison"\]/) };
const tint = {
  paper: blocks(SECTION, /\.pt-section/),
  dusk: { ...blocks(SECTION, /\.pt-section/), ...blocks(SECTION, /:root\[data-palette="dusk"\]\s+\.pt-section/) },
};

type Theme = "paper" | "dusk";
/** The value of each 5.1 token per theme, as the stylesheets resolve it on the surface where it is used. */
function token(name: string, theme: Theme): string {
  const s = theme === "paper" ? site.paper : site.dusk;
  const plot = theme === "paper" ? site.paper : plotDusk;
  const v: Record<string, string | undefined> = {
    "an-bg": plot["--an-bg"], "an-ink-1": plot["--an-ink-1"], "an-ink-2": plot["--an-ink-2"], "an-ink-3": plot["--an-ink-3"],
    "ink-long": plot["--series-1"], "ink-short": plot["--series-7"],
    "sh-0": s["--sh-0"], "sh-1": s["--sh-1"], "control-rule": s["--control-rule"], "sh-rule-soft": s["--sh-rule-soft"],
    focus: s["--focus"], "tint-long": tint[theme]["--pt-tint-long"], "tint-short": tint[theme]["--pt-tint-short"],
  };
  const out = v[name];
  if (!out || !/^#[0-9a-f]{6}$/i.test(out)) throw new Error(`${name} (${theme}) is not a hex colour: ${out}`);
  return out;
}

// UI spec 5.1, the 26 pairs of pt-ui-0/scripts/tokcheck_pt-ui-0.py: [fg, bg, minimum, Paper value, Dusk value].
const PAIRS: [string, string, number, number, number][] = [
  ["an-ink-1", "an-bg", 4.5, 15.64, 14.94], ["an-ink-1", "sh-0", 4.5, 13.76, 13.79], ["an-ink-1", "sh-1", 4.5, 14.62, 12.41],
  ["an-ink-2", "an-bg", 4.5, 8.68, 10.86], ["an-ink-2", "sh-0", 4.5, 0, 0], ["an-ink-2", "sh-1", 4.5, 0, 0],
  ["an-ink-3", "an-bg", 4.5, 6.69, 7.56], ["an-ink-3", "sh-0", 4.5, 5.88, 6.98], ["an-ink-3", "sh-1", 4.5, 6.25, 6.28],
  ["ink-long", "an-bg", 4.5, 6.13, 7.68], ["ink-long", "sh-0", 4.5, 0, 0], ["ink-long", "tint-long", 4.5, 5.63, 6.68],
  ["ink-short", "an-bg", 4.5, 5.50, 9.37], ["ink-short", "sh-0", 4.5, 0, 0], ["ink-short", "tint-short", 4.5, 5.10, 8.04],
  ["an-ink-1", "tint-long", 4.5, 0, 0], ["an-ink-1", "tint-short", 4.5, 0, 0],
  ["control-rule", "an-bg", 3, 5.00, 6.76], ["control-rule", "sh-0", 3, 4.40, 6.24], ["control-rule", "sh-1", 3, 0, 0],
  ["focus", "an-bg", 3, 15.64, 14.94], ["focus", "sh-0", 3, 0, 0], ["focus", "sh-1", 3, 0, 0],
  ["focus", "tint-long", 3, 0, 0], ["focus", "tint-short", 3, 0, 0],
  ["sh-rule-soft", "an-bg", 0, 1.44, 1.67],
];

describe("tokens (UI-1, UI spec 5.1)", () => {
  it("checks the 26 pairs of the PT-UI-0 token check", () => {
    expect(PAIRS).toHaveLength(26);
  });

  for (const [fg, bg, need, paper, dusk] of PAIRS) {
    it(`${fg} on ${bg}: at least ${need}:1 in both themes${paper ? `, ${paper} / ${dusk} as stated` : ""}`, () => {
      const p = contrast(token(fg, "paper"), token(bg, "paper"));
      const d = contrast(token(fg, "dusk"), token(bg, "dusk"));
      expect(p).toBeGreaterThanOrEqual(need);
      expect(d).toBeGreaterThanOrEqual(need);
      if (paper) {
        expect(p).toBeCloseTo(paper, 1);
        expect(d).toBeCloseTo(dusk, 1);
      }
    });
  }

  it("pair-trading.css defines only the two tints (and re-reads the leg inks); they are its only colour values", () => {
    const own = definedTokens(SECTION).filter((t) => !t.startsWith("--pt-ink-")).sort();
    expect(own).toEqual(["--pt-tint-long", "--pt-tint-short"]);
    expect(tint.paper).toMatchObject({ "--pt-tint-long": "#eef4fa", "--pt-tint-short": "#fbf4e2" });
    expect(tint.dusk).toMatchObject({ "--pt-tint-long": "#1b2836", "--pt-tint-short": "#2f2718" });
  });

  it("globals.css defines neither tint", () => {
    expect(definedTokens(GLOBALS).filter((t) => t.startsWith("--pt-"))).toEqual([]);
  });
});

describe("matrix ramp (UI-1, UI spec 5.2)", () => {
  const ADJACENT: Record<Theme, number[]> = { paper: [1.61, 1.71, 1.86, 1.93], dusk: [1.70, 1.95, 1.87, 1.72] };
  const HATCH: Record<Theme, number[]> = { paper: [15.64, 9.75, 5.70, 5.10, 9.82], dusk: [14.94, 8.81, 4.52, 6.18, 10.64] };

  for (const theme of ["paper", "dusk"] as const) {
    it(`${theme}: step 0 is the plot ground and the hatch inks are the plot's own tokens`, () => {
      expect(MATRIX_RAMP[theme][0]).toBe(token("an-bg", theme));
      expect(MATRIX_INK[theme]).toEqual({ ink: token("an-ink-1", theme), ground: token("an-bg", theme),
                                          faint: token("an-ink-3", theme) });
    });

    it(`${theme}: adjacent steps and the darkest step against the ground as stated`, () => {
      const r = MATRIX_RAMP[theme];
      r.slice(1).forEach((c, i) => expect(contrast(c, r[i])).toBeCloseTo(ADJACENT[theme][i], 1));
      expect(contrast(r[4], r[0])).toBeCloseTo(theme === "paper" ? 9.82 : 10.64, 1);
    });

    it(`${theme}: the sign hatch is at least 4.5:1 on every step`, () => {
      MATRIX_RAMP[theme].forEach((fill, step) => {
        const p = cellPaint(-[0.1, 0.3, 0.5, 0.7, 0.9][step], false, theme);
        expect(p.step).toBe(step);
        expect(p.hatch).toBe("sign");
        expect(p.fill).toBe(fill);
        const c = contrast(p.hatchInk, fill);
        expect(c).toBeGreaterThanOrEqual(4.5);
        expect(c).toBeCloseTo(HATCH[theme][step], 1);
      });
    });
  }
});
