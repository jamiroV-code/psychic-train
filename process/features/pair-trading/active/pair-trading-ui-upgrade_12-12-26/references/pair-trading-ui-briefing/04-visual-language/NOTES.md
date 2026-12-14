# 04 - Visual language: notes

Files here (verbatim from `main` @ `bf6ac2f6`):
- `globals.css` - full file, 77,165 bytes / 2,737 lines. Tokens section = lines 1-210: font faces (8-31), Skeleton "terminus" theme mapping (36-66), Paper tokens `:root` (69-147), Dusk overrides `:root[data-palette="dusk"]` (150-169), scoped dark plot override `[data-board-surface="comparison"]` (171-199), palette switch without cross-fade (201-208). The rest is shell and other pages' component CSS (`@layer base` from 210).
- `pair-trading.css` (27,621 bytes / 1,213 lines) - section stylesheet, imported by `web/app/pair-trading/layout.tsx`. Guard: no colour literal, every `var(--x)` defined (see 06-constraints).
- `pair-view.css` (118 lines) - Pair view only.
- `chart-ink.ts` - identity colours (tokens only).
- `postcss.config.mjs`, `package.json`, `vite.islands.config.mjs` (Svelte islands build), `root-layout.tsx` (`web/app/layout.tsx`, root shell, palette boot script).

Stack: Next.js 15.0.3 (App Router), React 19, Tailwind CSS v4.3 via `@tailwindcss/postcss` and `@import "tailwindcss"` in globals.css. There is **no `tailwind.config` and no `@theme` block**; design tokens are plain CSS custom properties. Skeleton UI v5 (`@skeletonlabs/skeleton`, theme "terminus", mapped onto the site tokens). Charts: Svelte 5 islands (`web/islands/*.svelte`, built by Vite into a bundle, mounted from React via `entry.js`) using `layerchart` 2.5 + `d3-scale` 4; the Timeline swim lanes are hand-written React SVG. Tests: vitest 2 + Testing Library + jsdom, Playwright 1.48+ (installed 1.63).

Fonts: self-hosted under `web/public/fonts` (OFL): Manrope 400/600 as "JustowlingSans" (body, `--font-sans`), Fraunces 500 as "JustowlingDisplay" (display headings). No Google Fonts / next/font.

Palettes: `html[data-palette="paper"|"dusk"]`, set before paint by `PALETTE_BOOT_SCRIPT` from localStorage `justowling.palette`, toggled by `ThemeToggle` via `applyPalette()` (`web/lib/palette.ts`). Paper = light warm paper; Dusk = dark warm grey. Token families: `--sh-*` shell surfaces, `--ink-*` text, `--accent`, `--focus`, `--sev-*` severity, `--an-*` analytic (plot) ground, `--series-1..8` categorical series.

## Dusk inconsistency (fact)
- `chart-ink.ts` comment: "The charts sit on the analytical ground (--an-*), which does not invert between Paper and Dusk, so each identity reads the same in both palettes."
- But `globals.css` lines 171-199 define a scoped dark plot: `:root[data-palette="dusk"] [data-board-surface="comparison"]` redefines `--an-*` and `--series-*` to dark values. Phase 07 put `data-board-surface="comparison"` on the Timeline stage (`TimelineSection.tsx`) and on the Pair evidence strip (`LegEvidencePanel.tsx`), so in Dusk those plots are dark, while the Screen chart, co-movement scatter and Pair ratio/leg charts (Svelte islands) still sit on the light `--an-*` ground inside a dark page (visible in `05-screenshots/*_dusk.png`). The Screener and Equities boards also use the dark scoped surface. So in Dusk the section currently mixes light and dark plots, and `chart-ink.ts`'s comment is out of date for the Timeline. The legs' series colours (`--series-1` long, `--series-7` short) also change value inside the dark surface.
