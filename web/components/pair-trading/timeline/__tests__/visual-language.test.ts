// Timetable v2 Slice 3 (Bundle B step 5; frozen 8.2; TT-32): the contrasts and the colour-blind separations of 8.2,
// read from globals.css in both themes. CVD: Machado, Oliveira and Fernandes (2009) at full severity, applied in
// linear RGB, distance as the Euclidean sRGB distance of the simulated colours (the spec's method).
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { blocks, paletteTokens } from "@/lib/pair-trading/__tests__/css-tokens";

const GLOBALS = readFileSync(path.resolve(__dirname, "../../../../app/globals.css"), "utf-8");
const site = paletteTokens(GLOBALS);
const plot = {
  paper: site.paper,
  dusk: { ...site.dusk, ...blocks(GLOBALS, /:root\[data-palette="dusk"\]\s+\[data-board-surface="comparison"\]/) },
};
type Theme = keyof typeof plot;

const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
const toLin = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const toSrgb = (c: number) => {
  const x = Math.min(1, Math.max(0, c));
  return x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055;
};
const lum = (hex: string) => { const [r, g, b] = rgb(hex).map(toLin); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contrast = (a: string, b: string) => { const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x); return (hi + 0.05) / (lo + 0.05); };

const MACHADO: Record<"protan" | "deutan" | "tritan", number[][]> = {
  protan: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deutan: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
  tritan: [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
};
function simulate(hex: string, kind: keyof typeof MACHADO | "normal"): number[] {
  if (kind === "normal") return rgb(hex);
  const l = rgb(hex).map(toLin);
  return MACHADO[kind].map((row) => toSrgb(row[0] * l[0] + row[1] * l[1] + row[2] * l[2]));
}
const distance = (a: string, b: string, kind: keyof typeof MACHADO | "normal") => {
  const [x, y] = [simulate(a, kind), simulate(b, kind)];
  return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
};

const tok = (name: string, theme: Theme) => {
  const v = (plot[theme] as Record<string, string | undefined>)[name];
  if (!v || !/^#[0-9a-f]{6}$/i.test(v)) throw new Error(`${name} (${theme}) is not a hex colour: ${v}`);
  return v.toLowerCase();
};

// 8.2: [token, Paper hex, Paper ratio, Dusk hex, Dusk ratio] on --an-bg.
const CONTRAST: [string, string, number, string, number][] = [
  ["--series-1", "#2463a0", 6.13, "#6db3f2", 7.68],
  ["--series-7", "#8a6000", 5.50, "#eab849", 9.37],
  ["--an-ink-1", "#27211c", 15.64, "#f6eee3", 14.94],
  ["--an-ink-3", "#65594d", 6.69, "#b8aa98", 7.56],
  ["--an-axis", "#857361", 4.47, "#9d9284", 5.63],
  ["--an-grid", "#ded5c8", 1.43, "#332e29", 1.28],
];

// 8.2 colour-blind separation: [pair, theme, normal, protan, deutan, tritan].
const CVD: [[string, string], Theme, number, number, number, number][] = [
  [["--series-1", "--series-7"], "paper", 0.744, 0.658, 0.661, 0.625],
  [["--series-1", "--series-7"], "dusk", 0.825, 0.758, 0.727, 1.010],
  [["--series-1", "--series-4"], "paper", 0.224, 0.187, 0.115, 0.284],
  [["--series-1", "--series-4"], "dusk", 0.244, 0.122, 0.044, 0.586],
];

describe("frozen 8.2 tokens (TT-32)", () => {
  it.each(CONTRAST)("%s: the stated hex and contrast on --an-bg in both themes", (name, paperHex, paperRatio, duskHex, duskRatio) => {
    expect(tok(name, "paper")).toBe(paperHex);
    expect(tok(name, "dusk")).toBe(duskHex);
    expect(tok("--an-bg", "paper")).toBe("#fffdf8");
    expect(tok("--an-bg", "dusk")).toBe("#1d1b18");
    expect(contrast(paperHex, "#fffdf8")).toBeCloseTo(paperRatio, 2);
    expect(contrast(duskHex, "#1d1b18")).toBeCloseTo(duskRatio, 2);
  });

  it.each(CVD)("%j (%s): the stated distances normal, protan, deutan, tritan", ([a, b], theme, n, p, d, t) => {
    const [x, y] = [tok(a, theme), tok(b, theme)];
    expect(distance(x, y, "normal")).toBeCloseTo(n, 3);
    expect(distance(x, y, "protan")).toBeCloseTo(p, 3);
    expect(distance(x, y, "deutan")).toBeCloseTo(d, 3);
    expect(distance(x, y, "tritan")).toBeCloseTo(t, 3);
  });

  it("the leg inks stay apart under every deficiency (the reason violet is never a leg ink)", () => {
    for (const theme of ["paper", "dusk"] as const) {
      for (const k of ["protan", "deutan", "tritan"] as const) {
        expect(distance(tok("--series-1", theme), tok("--series-7", theme), k)).toBeGreaterThan(0.6);
      }
    }
  });
});

// --- TT-31, TT-33: colour encodes the leg only; kind by shape; date basis by outline; both legs ------------------

describe("marks (TT-31, TT-33)", () => {
  const mountLanes = async (both = false) => {
    const { cleanup, render } = await import("@testing-library/react");
    cleanup();
    const React = await import("react");
    const { Timetable } = await import("@/components/pair-trading/timeline/Timetable");
    const { assembleLanes, buildEvents, decodeStubs } = await import("@/components/pair-trading/timeline/stubs");
    const { toMs } = await import("@/components/pair-trading/timeline/layout");
    const { LANES, STUB_FLAG } = await import("@/lib/types/pair-trading/timeline");
    const { timelineV2 } = await import("./fixtures-v2");
    const r = timelineV2();
    if (both) {
      const i = r.stubs.id.indexOf("l-pepe");
      r.stubs.flags[i] |= STUB_FLAG.both_legs;
    }
    const label = (id: string) => r.sources.find((s) => s.source_id === id)?.label ?? id;
    const lanes = assembleLanes(r, buildEvents(r, decodeStubs(r), label), LANES, label);
    const win = { from: toMs(r.range.start), to: toMs(r.range.end, true) };
    render(React.createElement(Timetable, { lanes, window: win, range: win, width: 2400, today: win.from, selectedId: null,
                                            onOpen: () => undefined }));
    return document.querySelectorAll<HTMLElement>(".pt-tl-mark, .pt-tl-cluster");
  };

  it("every kind has one shape of its own; the shape and the basis never set a colour", async () => {
    const { EVENT_KINDS } = await import("@/lib/types/pair-trading/timeline");
    const marks = await mountLanes();
    const shapeOf = new Map<string, string>();
    for (const m of marks) {
      if (!m.dataset.kind || m.dataset.precision === "month" || m.dataset.precision === "quarter") continue;
      const prev = shapeOf.get(m.dataset.kind);
      expect(prev === undefined || prev === m.dataset.shape, m.dataset.kind).toBe(true);
      shapeOf.set(m.dataset.kind, m.dataset.shape!);
      expect(m.getAttribute("style") ?? "").not.toMatch(/color|fill|stroke|--series|--pt-ink/);
    }
    expect(new Set(shapeOf.values()).size).toBe(shapeOf.size);              // one kind, one shape
    expect([...shapeOf.keys()].every((k) => (EVENT_KINDS as readonly string[]).includes(k))).toBe(true);
    const css = readFileSync(path.resolve(__dirname, "../../../../app/pair-trading/pair-trading.css"), "utf-8");
    // No rule keyed on a kind, a shape or a basis sets a colour token other than the mark ink
    const rules = css.split("}").filter((r) => /\.pt-tl-mark(--(diamond|circle|square|tick|bar|bracket))|data-kind|data-basis/.test(r));
    for (const r of rules) expect(r, r).not.toMatch(/--series-|--pt-ink-(long|short)|#[0-9a-f]{3,6}\b/i);
  });

  it("a leg's row draws its marks in the leg ink; other coins neutral (data-leg)", async () => {
    const marks = [...(await mountLanes())];
    const pepe = marks.find((m) => m.dataset.id === "l-pepe")!;          // the long leg's listing
    expect(pepe.dataset.leg).toBe("long");
    expect(marks.filter((m) => m.dataset.id?.startsWith("v")).every((m) => m.dataset.leg === undefined)).toBe(true);
    const css = readFileSync(path.resolve(__dirname, "../../../../app/pair-trading/pair-trading.css"), "utf-8");
    expect(css).toMatch(/button\.pt-tl-mark\.pt-tl-mark\[data-leg="long"\][^{]*\{\s*color: var\(--pt-ink-long\);/);
    expect(css).toMatch(/button\.pt-tl-mark\.pt-tl-mark\[data-leg="short"\][^{]*\{\s*color: var\(--pt-ink-short\);/);
    expect(css).toMatch(/\.pt-tl-glyph \{[^}]*stroke: currentColor;/);
  });

  it("a both-legs item draws the double ring on both leg rows and is one event", async () => {
    const marks = [...(await mountLanes(true))].filter((m) => m.dataset.id === "l-pepe");
    expect(marks.map((m) => m.dataset.testid).sort()).toEqual(["pt-tl-mark-l-pepe", "pt-tl-mark-l-pepe-both"]);
    expect(marks.every((m) => m.dataset.leg === "both")).toBe(true);
    const tops = marks.map((m) => parseFloat(m.style.top));
    expect(tops[0]).not.toBe(tops[1]);                                       // two rows
  });
});
