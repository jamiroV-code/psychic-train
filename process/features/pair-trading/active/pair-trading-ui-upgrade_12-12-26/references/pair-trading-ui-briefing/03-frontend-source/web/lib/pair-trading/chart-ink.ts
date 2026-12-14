// Pair Trading identity colours (UI adoption, owner 2026-11-26). Every value is a token of the justowling palette in
// app/globals.css, never a literal. The charts sit on the analytical ground (--an-*), which does not invert between
// Paper and Dusk, so each identity reads the same in both palettes. Colour carries identity only (REF 13): the legs
// take categorical slots that are neither the green nor the red slot, BTC is the plot's darkest ink (drawn dashed),
// every other coin is faint plot ink.
export type InkKind = "btc" | "long" | "short" | "other";

export const PT_INK: Readonly<Record<InkKind, string>> = {
  btc: "var(--an-ink-1)",
  long: "var(--series-1)",
  short: "var(--series-7)",
  other: "var(--an-ink-3)",
};

/** Text on a button filled with a leg colour: the plot ground, as on the rail's current-page link. */
export const PT_ON_INK = "var(--an-bg)";

/** The identities as CSS custom properties (`--pt-ink-long`, ...), set once on the section so the islands and the
 *  section stylesheet read the same values as the React components. */
export function inkVars(): Record<string, string> {
  return Object.fromEntries(Object.entries(PT_INK).map(([k, v]) => [`--pt-ink-${k}`, v]));
}
