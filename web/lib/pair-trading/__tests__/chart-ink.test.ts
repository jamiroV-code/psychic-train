import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { SERIES } from "@/lib/chart-palette";
import { PT_INK, PT_ON_INK, inkVars } from "@/lib/pair-trading/chart-ink";

// The tokens as the browser resolves them in each palette: `:root` first, then the `[data-palette="dusk"]` overrides.
const css = readFileSync(path.resolve(__dirname, "../../../app/globals.css"), "utf-8");

function block(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  if (start < 0) throw new Error(`no ${selector} block in globals.css`);
  const body = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries([...body.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
}

const ROOT = block(":root");
const PALETTES = { paper: ROOT, dusk: { ...ROOT, ...block(':root[data-palette="dusk"]') } };

function resolve(value: string, tokens: Record<string, string>): string {
  const m = /^var\((--[\w-]+)\)$/.exec(value);
  if (!m) return value;
  const next = tokens[m[1]];
  if (next === undefined) throw new Error(`${m[1]} is not defined in globals.css`);
  return resolve(next, tokens);
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("Pair Trading identity colours", () => {
  it("are palette tokens, never literals", () => {
    for (const v of [...Object.values(PT_INK), PT_ON_INK]) expect(v).toMatch(/^var\(--[\w-]+\)$/);
  });

  it("resolve to the same colour in Paper and Dusk (the analytical ground never inverts)", () => {
    for (const v of [...Object.values(PT_INK), PT_ON_INK, "var(--an-bg)"]) {
      expect(resolve(v, PALETTES.dusk)).toBe(resolve(v, PALETTES.paper));
    }
  });

  it("legs follow the canvas mirror in chart-palette.ts", () => {
    expect(resolve(PT_INK.long, ROOT)).toBe(SERIES.primary);
    expect(resolve(PT_INK.short, ROOT)).toBe(SERIES.amber);
  });

  it("legs and BTC read as text on the plot ground in both palettes; other coins stay visible", () => {
    for (const tokens of Object.values(PALETTES)) {
      const ground = resolve("var(--an-bg)", tokens);
      for (const kind of ["btc", "long", "short"] as const) {
        expect(contrast(resolve(PT_INK[kind], tokens), ground)).toBeGreaterThanOrEqual(4.5);
      }
      expect(contrast(resolve(PT_INK.other, tokens), ground)).toBeGreaterThanOrEqual(3);
    }
  });

  it("a filled leg button keeps its label readable", () => {
    for (const kind of ["long", "short"] as const) {
      expect(contrast(resolve(PT_INK[kind], ROOT), resolve(PT_ON_INK, ROOT))).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("colour carries identity only: distinct legs, no green or red slot, no status colour", () => {
    const used = Object.values(PT_INK);
    expect(new Set(used).size).toBe(used.length);
    for (const v of used) expect(v).not.toMatch(/--series-(3|6|8)\b|--sev-/);
  });

  it("are exposed as --pt-ink-* custom properties", () => {
    expect(inkVars()).toEqual({
      "--pt-ink-btc": "var(--an-ink-1)",
      "--pt-ink-long": "var(--series-1)",
      "--pt-ink-short": "var(--series-7)",
      "--pt-ink-other": "var(--an-ink-3)",
    });
  });
});
