import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { resolve } from "node:path";

/**
 * Builds the Svelte/LayerChart islands as a standalone ES module.
 *
 * Deliberately separate from Next's build: Next runs on webpack and Svelte 5's
 * supported bundler is Vite, so rather than force a .svelte loader into the
 * Next pipeline, the island is compiled on its own and dropped into public/.
 * Next never has to know Svelte exists.
 *
 * Trade-off, and the main thing the pilot is meant to expose: this does NOT
 * rebuild on `pnpm dev`. Editing a .svelte file means re-running
 * `pnpm build:islands`. Acceptable for one chart; it is the first thing that
 * would hurt at five.
 */
export default defineConfig({
  // Next owns public assets; copying them into public/islands duplicates fonts.
  publicDir: false,
  plugins: [svelte({ emitCss: true })],
  build: {
    lib: {
      // Two entries (PT-UI-4, UI-69): Pair Trading has its own, so neither side fetches the other's charts.
      entry: {
        "spread-chart": resolve(import.meta.dirname, "islands/entry.js"),
        "pair-trading": resolve(import.meta.dirname, "islands/pair-trading-entry.js"),
      },
      formats: ["es"],
    },
    outDir: resolve(import.meta.dirname, "public/islands"),
    emptyOutDir: true,
    cssCodeSplit: false,
    // The island is loaded by a modern browser via a native dynamic import.
    target: "es2022",
    rollupOptions: {
      output: {
        // React imports these by stable URLs (spread-chart.js, pair-trading.js),
        // so the entries cannot be hashed. Chunks stay hashed and split:
        // LayerChart pulls its heavier marks in through dynamic imports, and
        // splitting keeps those off the initial request instead of inlining them.
        entryFileNames: "[name].js",
        chunkFileNames: "chunks/[name]-[hash].mjs",
        assetFileNames: "spread-chart.[ext]",
      },
    },
  },
});
