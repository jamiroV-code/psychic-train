import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { inkVars } from "@/lib/pair-trading/chart-ink";
import { definedTokens, paletteTokens, usedTokens } from "./css-tokens";

const GLOBALS = readFileSync(path.resolve(__dirname, "../../../app/globals.css"), "utf-8");
const SECTION = readFileSync(path.resolve(__dirname, "../../../app/pair-trading/pair-trading.css"), "utf-8");

describe("pair-trading.css tokens", () => {
  it("every var(--…) is defined in globals.css, set by inkVars on the section, one of the two tints or registered here with @property", () => {
    const registered = [...SECTION.matchAll(/@property\s+(--[\w-]+)/g)].map((m) => m[1]);
    const known = new Set([...definedTokens(GLOBALS), ...Object.keys(inkVars()), ...registered, "--pt-tint-long", "--pt-tint-short"]);
    const used = usedTokens(SECTION);
    expect(used.length).toBeGreaterThan(0);
    expect(used.filter((name) => !known.has(name))).toEqual([]);
  });

  it("the stylesheet sets no colour literal beyond the two tints of UI spec 5.1, Paper and Dusk", () => {
    const body = SECTION.replace(/\/\*[\s\S]*?\*\//g, "");
    const tints = body.match(/--pt-tint-(?:long|short)\s*:\s*#[0-9a-f]{6}\s*;/gi) ?? [];
    expect(tints).toHaveLength(4);
    const rest = body.replace(/--pt-tint-(?:long|short)\s*:\s*#[0-9a-f]{6}\s*;/gi, "");
    expect(rest.match(/#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(/gi) ?? []).toEqual([]);
  });

  it("the palette blocks are found however they are formatted", () => {
    const css = ':root{--a:#111;--b: var(--a) ;}\n:root[data-theme="x"] {--c:#222;}\n'
      + ':root[ data-palette = "dusk" ]\r\n{\r\n  --a: #eee;\r\n}\r\n';
    expect(paletteTokens(css)).toEqual({ paper: { "--a": "#111", "--b": "var(--a)" }, dusk: { "--a": "#eee", "--b": "var(--a)" } });
  });

  it("an undefined token is reported", () => {
    const known = new Set(definedTokens(":root { --sh-1: #fff; }"));
    expect(usedTokens(".x { color: var(--sh-1); background: var( --nope, var(--sh-1)); }").filter((n) => !known.has(n)))
      .toEqual(["--nope"]);
  });
});
