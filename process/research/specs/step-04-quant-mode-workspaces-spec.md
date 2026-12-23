---
name: research:step-04-quant-mode-workspaces-spec
description: "Step 4 SPEC of the quant-platform roadmap: site-wide Quant Mode (QuantModeProvider in the root layout, data-quant-mode on <html>, chrome collapse that never unmounts FreshnessStrip or ChartStatus), the site keymap and Cmd/Ctrl+K palette lifted from Pair Trading, the transform dock with a band-free no_verdict-compliant monitoring subset (D-40), and the /api/workspaces saved-layout router."
keywords: step 4, quant mode, QuantModeProvider, data-quant-mode, chrome collapse, telemetry line, FreshnessStrip, ChartStatus, keymap, palette, cmd+k, g chords, transform dock, monitoring ops, share_below, standardized, band-free, no_verdict, D-2, D-40, workspaces, optimistic revision, workbench keys
date: 21-12-26
revision: r1.2 (22-12-26) — owner decisions S34-Q1..Q5 recorded (all A, no content change). r1.1 (21-12-26) — validation pass applied (2 HIGH: scope module location vs Step 2 import guard, series ids under the no_verdict value check; 3 MEDIUM: workspaces router list, shift combos vs `?`, boot order for `?quant=`). r1: first draft with Step 3 r1 before Step 2 PLAN (owner decision 11)
status: VALIDATED-DRAFT (r1.2, lean single-pass validation 21-12-26, owner decisions 22-12-26). No PLAN, no code. Depends on Step 3 (step-03-synced-chart-stack-spec.md r1), Step 2 (r3 + addendum S34), D-40 (approved 21-12-26 with owner syncs).
---

# Step 4: Site-wide Quant Mode, transform dock, keyboard and saved workspaces

**STATUS: VALIDATED-DRAFT r1.2.** Owner decisions S34-Q1..Q5 taken 22-12-26 (all A). No PLAN, no code. Section (f) adds Step 4's requirements on Step 2 to addendum S34.

## Summary

Step 4 turns the Pair Trading section's Quant Mode into a site-wide mode and gives it tools. (1) A
`QuantModeProvider` in `web/app/layout.tsx` owns `data-quant-mode` on `<html>` for every route; pressing `q` collapses
the rail, hides page prose and folds the `FreshnessStrip` to one 28 px telemetry line, while `AppNav`,
`<FreshnessStrip />` and every `<ChartStatus />` stay mounted. (2) The Pair Trading keymap and palette become the site
keymap: one keydown listener, `g` chords to every route, Cmd/Ctrl+K for routes, series and workspaces; sections still
register their own keys. (3) A transform dock adds verdict-free transforms to catalog-backed charts. On **monitoring
pages** (every route except `/backtest`, `/research/*`, `/workbench`) only a fixed band-free subset is offered and every
payload passes `no_verdict.py` (D-40 owner sync). (4) `/api/workspaces` saves named layouts (panes, transforms, range
presets) with optimistic revisions.

**Sources, in conflict order:** (1) `main` at `5f330572`; (2) D-40 approved text (21-12-26), D-44, Step 2 r3, Step 3 r1,
Pair Trading UI spec 4.3, 8.7, 8.9, 9.4 and PT code (`web/lib/pair-trading/{quant-mode,keymap}.ts`,
`web/components/pair-trading/shared/{SectionKeys,QuantModeToggle,Palette}.tsx`, `pair-trading.css` Quant Mode block),
`api/tests/pair_trading/no_verdict.py` (`FIELD_WORDS`, `VALUE_WORDS`), `api/routers/chart_markers.py`; (3) roadmap
§4.3 and Phase 1.

**Out of scope:** backtest stack (`T` key) and any backtest number (Steps 5-6 own `/backtest`); retrospective
diagnostics on monitoring pages (never); new datasets or catalog domains; mobile Quant Mode below 1024 px (unchanged
from PT: the attribute is set, no layout rule applies).

---

## Facts on `main` that shape Step 4

| # | Fact | Where |
|---|---|---|
| F1 | PT Quant Mode: key `pt.quantMode` in `localStorage`, attribute `data-quant-mode` on `<html>`, boot script in the section layout, `clearQuantMode()` removes the attribute when the section unmounts; CSS at ≥ 1024 px in `pair-trading.css`. | `web/lib/pair-trading/quant-mode.ts`, `pair-trading.css:2427-2463` |
| F2 | PT keymap: registry with single keys, `g x` sequences (1 s), `mod+k`; single keys off in text fields and dialogs and switchable (SC 2.1.4, key `pt.singleKeys`). No `shift+` support. | `web/lib/pair-trading/keymap.ts` |
| F3 | PT bindings: `g s`, `g p`, `g t`, `1`-`5`, `l`/`s` on a focused row, `x`, `/`, `j`, `e`, `q`, `?`, `mod+k`. | `SectionKeys.tsx`, PT spec 8.7, D-44 |
| F4 | Root layout: palette boot script, `FreshnessProvider`, `.app-shell` = `AppNav` + `.app-main`. | `web/app/layout.tsx` |
| F5 | `no_verdict.py` `FIELD_WORDS` include `score`, `rank`, `signal`, `confidence`, `pressure`...; `VALUE_WORDS` add `buying`, `selling`... Step 2's `pct_rank` op and its `rank` field, and `robust_z`'s static ±2/±3 bands, would fail D-40 on monitoring pages as specified in Step 2 r3. | `api/tests/pair_trading/no_verdict.py:34-37`, Step 2 (b) |
| F6 | `chart_markers.py` is the precedent for a small storage router with optimistic revisions and a bounded body. | `api/routers/chart_markers.py` |

---

## (a) Site-wide Quant Mode

- **Provider.** `web/lib/quant/quant-mode.ts` (moved from PT; PT path re-exports) and
  `web/components/quant/QuantModeProvider.tsx` mounted in `web/app/layout.tsx` inside `FreshnessProvider`. The boot
  script moves to the root `<head>` next to `PALETTE_BOOT_SCRIPT`, so every route paints in the stored mode (no flash).
  The attribute is always present (`"true"|"false"`); `clearQuantMode()` on PT unmount is removed (the mode is now
  site-wide). Storage key stays `pt.quantMode`, so a device's existing choice carries over.
- **Shared links.** `?quant=1` / `?quant=0` sets the mode for that browser tab only (`sessionStorage`), never the device
  choice, and the parameter is removed from the address bar after it is read. The root boot script reads, in order,
  the `quant` URL parameter, then `sessionStorage`, then `localStorage`, before first paint. Design call: a link can open in Quant
  Mode without changing someone's preference; QU-6's "device preference, not view state" stays true.
- **Switch.** Key `q` (site keymap), and the pill (`QuantModeToggle`, moved to `web/components/quant/`) in each page
  header slot; on PT it stays where it is.
- **What changes at ≥ 1024 px** (one stylesheet `web/app/quant-mode.css`, imported by the root layout; the PT block
  moves there, PT-specific rules stay in `pair-trading.css`):
  1. `.app-shell` columns `0 1fr`, `.app-rail` hidden (visibility, zero width), as PT today. The rail reopens as an
     overlay while a `g` chord is pending or the palette is open, then hides again.
  2. Page prose hides: every element marked `data-qm="hide"` (mastheads, blurbs, the owl illustration, explanatory
     drawers' closed summaries). Pages opt their prose in by attribute; no page-specific selector in the global sheet.
  3. `FreshnessStrip` folds to its 28 px bar line (Brussels clock, domain health dot, item count button) plus, on pages
     with a dock, the workspace selector and the active transform chips. Its `role="alert"` items are never folded.
  4. `ChartStatus` shrinks to a corner dot that expands on focus or click; its text stays in the DOM
     (`aria-describedby`), and a non-ok state keeps the full one-line text visible.
- **What never changes:** `AppNav`, `<FreshnessStrip />`, every `<ChartStatus />`, `CoinGeckoAttribution` and the skip
  link stay mounted in both states (`freshness-coverage-guard.test.ts` unchanged; E2E checks the DOM in both states on
  every route of the inventory).

## (b) Site keymap and palette

- **Registry.** `web/lib/keymap.ts` (moved from PT; PT re-exports) gains `shift+` combos for non-printing keys only (`"shift+ArrowUp"`; printed keys such as `?` keep matching on
  `e.key`, so `?` never needs `shift+`) and a
  scope order: bindings registered by a section (`scope: "section"`) are tried before site bindings (`scope: "site"`),
  so a section key shadows a site key with the same keys while the section is mounted. A section binding that returns
  `false` passes the key on: PT's `l` (set long on a focused row) wins on a focused row, the dock's `l` (log scale)
  everywhere else `[PLAN VERIFY: CoinTable's l returns false without a focused row]`. Rules of F2 unchanged; the
  single-key switch key becomes `singleKeys` (reads `pt.singleKeys` once as its default).
- **One listener.** `SiteKeys` in the root layout owns the only `keydown` listener and the key list (`?`). PT's
  `SectionKeys` keeps its API (`useKeyBinding`) but registers into the site keymap with `scope: "section"` instead of
  adding a listener.
- **Site keys:**

| Keys | Action | Where |
|---|---|---|
| `q` | Quant Mode on or off | everywhere |
| `?` | Key list (shows only registered keys) | everywhere |
| `mod+k` | Palette | everywhere |
| `g h` `g c` `g e` `g r` `g b` `g n` `g a` `g x` `g o` `g f` `g y` `g w` | Home, screener, equities, regime, bitcoin context, narrative, pairs, pair trading, on-chain, perp, system, workbench | everywhere (PT's `g s`/`g p`/`g t` keep their section meaning; no site chord uses `s`, `p` or `t`) |
| `[` / `]` / `0` | Zoom out / in / reset the focused or first stack | pages with a stack |
| `m` | Drop a chart marker at the cursor (existing `/api/chart-markers`, revision-checked) | pages with a stack |
| `a` / `o` | Add a synced pane / overlay a series in the focused pane (opens the series picker) | `/workbench` |
| `shift+ArrowUp` / `shift+ArrowDown` | Move the focused pane up / down | `/workbench` |
| Dock keys (c) | Transforms | where the op is allowed |

  Routes that ship later get their chord in the PR that adds the route: `/portfolio` `g l`, `/backtest` `g k`,
  `/research` `g d`, `/research/momentum` `g m`, `/system/operator` `g u`. None collides with a site or PT chord.
- **Palette** (`web/components/quant/Palette.tsx`, generalised from PT's): groups Route (all inventory routes), Series
  (`GET /api/catalog/series?q=`, debounced 150 ms, max 20; choosing one opens it on `/workbench`), Workspace
  (`GET /api/workspaces`), plus groups a section registers while mounted (PT: coins, views, journal entries). WAI-ARIA
  combobox in a dialog, as PT.

## (c) Transform dock

- **Placement.** A floating, translucent dock (bottom-right of `.app-main`, ≥ 1024 px, Quant Mode on, only on pages that
  host at least one dock target). A **dock target** is a chart a page wraps in `<QuantOverlay seriesIds=... />`; when a
  transform is active, the wrapper renders a Step 3 `SyncedStack` pane under the chart (same page bus, same range) with
  the transformed series. The page's own chart is never changed or replaced.
- **Ops and keys.**

| Key | Dock action | Catalog op (Step 2) | Monitoring alias (op · output fields) | Monitoring pages | `/workbench` |
|---|---|---|---|---|---|
| `r` | Raw (clear transforms) | none | — | yes | yes |
| `l` | Log price scale | client scale only | — | yes | yes |
| `z` | Robust standardized value | `robust_z` | `standardized_robust` · `standardized`, `scale_source` | yes, **no bands** | yes, bands ±2/±3 allowed |
| `p` | Share of prior values below | `pct_rank` (`scale="pct"`, `lower=false` only on monitoring) | `share_below` · `share_below` (0-100) | yes, **no 10/90 zones** | yes, any scale, zones allowed |
| `k` | Rolling beta (Kalman filtered) | `kalman_beta` | same · `beta`, `alpha`, `residual`, `std_innovation` | only where the page declares two series (pair pages) | yes |
| — | Rolling correlation with interval | `fisher_corr` | same · `r`, `ci_low`, `ci_high` (interval drawn as two thin lines, not a shaded band) | pair pages | yes |
| — | Volatility (Parkinson, Garman-Klass, Yang-Zhang) | `vol_*` | same · `vol` | OHLC targets | yes |
| — | Drawdown | `drawdown` | same · `drawdown` | yes | yes |
| `b` | Change points (online) | `cusum`, `page_hinkley`, `adwin` | same · markers `kind="change_point"`, no label text | yes (markers only) | yes |
| `b` (second press) | Structural breaks (retrospective) | `pelt` (diagnostic, worker) | — | **no** | yes, with the `RETROSPECTIVE · EXPLORATORY ONLY` badge |
| `h` | Regime heatmap | `regime_heatmap` | — | **no** | yes, badge |
| `c` | Lead-lag (pre-whitened CCF) | `ccf_prewhitened` | — | **no** | yes, badge |
| — | Event study fan | `event_composite` | — | **no** (its 10/90 band) | yes |
| `t` | Backtest stack | Steps 5-6 | — | **no** | feature-detected; absent until `/backtest` answers 200 |

  `MONITORING_OPS = {robust_z, pct_rank, kalman_beta, fisher_corr, vol_parkinson, vol_garman_klass, vol_yang_zhang,
  drawdown, cusum, page_hinkley, adwin}` plus, once MF-3 lands, `simple_return` and `log_return` (D-44 trailing
  returns). No `xs_*`, `derive`, `study` or `diagnostic` op is ever in the set. A key whose op is not allowed on the
  current page is **not registered** there (no key does nothing; the key list does not show it).
- **D-40 rules on monitoring pages (owner sync 1).** Transforms are numbers with units, drawn as plain lines or
  markers; no horizontal threshold line, no shaded zone, no colour by value, no words other than the alias names and
  units. Requests from monitoring pages always send `scope: "monitoring"` through one helper
  (`web/lib/quant/monitoring-query.ts`); `web/lib/quant/research-query.ts` (the only place that sends
  `scope: "research"`) may be imported only under `web/app/workbench/`, `web/app/research/`, `web/app/backtest/`
  (guard S4-G5).
- **Page coverage** (dock targets need catalog ids; Step 2 inventory and addendum S34 R5):

| Route | Dock targets | Notes |
|---|---|---|
| `/regime` | net liquidity, components (`regime:justowling:*:1d:value`, `macro:fred:*`) | |
| `/bitcoin-context` | raw HTF factors (`htf:justowling:BTC:1d:*` raw fields only) | `*_rank` series are not offered as targets (name) |
| `/onchain` | `onchain:*` raw series | the page's own rolling-180d-z line stays as it is |
| `/perp` | `funding:*`, `perp:hyperliquid:*` | D-33 untouched: no level, probability or sizing text |
| `/screener` | the focused coin's `ohlcv:hyperliquid-perp:{SYM}:4h` `[PLAN VERIFY: screener source vs catalog group]` | |
| `/narrative` | basket series after S34 R5 | |
| `/pair-trading`, `/pair-trading/pair` | leg bars and pair ratio after S34 R5; `k` and correlation on the Pair page | PT 9.4 boundary: banded forms stay on `/workbench` |
| `/`, `/equities`, `/pairs`, `/system`, `/portfolio` | none (not indexed or no time chart) | chrome collapse only; "Open in workbench" absent |

## (d) Saved workspaces (`/api/workspaces`)

- Files: `api/routers/workspaces.py` (`prefix="/api/workspaces"`), `api/models/workspaces.py` (strict, `extra="forbid"`),
  `api/data/workspaces.py` (read/write under `<SCREENER_DATA_ROOT>/workspaces/{id}.json`, atomic write with the existing
  `_atomic_write_bytes`, one lock file for the folder).
- Endpoints: `GET /api/workspaces` (list: id, name, route, revision, updated_at), `GET /api/workspaces/{id}`,
  `POST /api/workspaces` (create; server assigns `id` = 16 hex from `secrets.token_hex`), `POST /api/workspaces/{id}` (update;
  body carries `expected_revision`; mismatch ⇒ 409 with the current document), `DELETE /api/workspaces/{id}?expected_revision=N`
  (a query parameter, no body, as `chart_markers` does; the same 409). Body ≤ 32 KiB (bounded read as `chart_markers`), ≤ 200 workspaces (else 409 `limit`).
- Document: `{id, name (1-64 chars), route ("/workbench" or a monitoring route), revision, created_at, updated_at,
  range: {preset: "7d"|"30d"|"90d"|"1y"|"5y"|"all"} | {from_ms, to_ms}, asof_ms | null,
  panes: [Step 3 PaneDef with transforms]}`.
- Validation: series ids match the Step 2 grammar (not checked against the live index, so a workspace survives a source
  turned off; the UI shows such a pane as missing); if `route` is a monitoring route, every op must be in
  `MONITORING_OPS` with monitoring params (same function Step 2 uses, imported from
  `api/analytics/transform_scope.py` `[STEP-2 REQ R8]`), else 422.
- Names are the owner's own text (like PT journal entries): exempt from `no_verdict.py`, never generated.
- Registration: `workspaces.py` joins `UTILITY_ROUTERS` in `test_freshness_coverage_guards.py`, as `chart_markers.py`
  is (checked on `main`); it stores layouts and serves no chart data, so D-40's "research page routers get a domain"
  rule does not apply. No dataset, no domain.
- UI: workspace selector on the telemetry line and in the palette; "Save", "Save as", "Rename", "Delete"; a 409 shows
  "Changed elsewhere: reload or save as new" and never overwrites.

## (e) Files

New: `web/lib/quant/{quant-mode.ts, monitoring-query.ts, research-query.ts, workspaces-client.ts}`, `web/lib/keymap.ts`,
`web/components/quant/{QuantModeProvider, QuantModeToggle, SiteKeys, KeyList, Palette, TransformDock, QuantOverlay,
WorkspaceSelector}.tsx`, `web/app/quant-mode.css`; `api/routers/workspaces.py`, `api/models/workspaces.py`,
`api/data/workspaces.py`; tests `web/lib/__tests__/{keymap-site, quant-mode-site, research-query-scope-guard}.test.ts`,
`web/components/quant/__tests__/*.test.tsx`, `web/e2e/{quant-mode-site, transform-dock, workspaces}.spec.ts`,
`api/tests/routers/test_workspaces.py`, `api/tests/tooling_guards/test_quant_monitoring_scope.py`.
Modified: `web/app/layout.tsx` (provider, boot script, stylesheet, `SiteKeys`), PT `quant-mode.ts`, `keymap.ts`,
`SectionKeys.tsx`, `QuantModeToggle.tsx` (re-exports or registration only), `web/app/pair-trading/layout.tsx` (boot
script removed), `pair-trading.css` (Quant Mode block moved), page components that mark prose `data-qm="hide"` and wrap
dock targets, `web/components/shell/AppNav.tsx` (overlay reopen), `web/components/screener/FreshnessStrip.tsx` and
`web/components/chart/ChartStatus.tsx` (folded forms, CSS hooks only), `api/main.py` (one `include_router`),
`test_freshness_coverage_guards.py` (one entry).
Untouched: every page router and model, `no_verdict.py` (word lists and exemptions), `test_perp_label_scope.py`, D-33/D-34 components'
label scopes.

## (f) Requirements on Step 2 (added to addendum S34)

| # | Requirement |
|---|---|
| R8 | `api/analytics/transform_scope.py` (outside the `transforms/` package and stdlib-only, so importing it from a router never loads `api.analytics.transforms` or Polars and S2-G10's `import api.main` check stays green; a test asserts `MONITORING_OPS ⊆ TRANSFORMS`): `MONITORING_OPS`, the alias map (op and output-field names), monitoring parameter limits (`pct_rank`: `scale="pct"`, `lower=false`) and `check_scope(scope, chain) -> None \| error`, used by the catalog query and the workspaces router. |
| R9 | Monitoring-scope responses: `transform_chain[].op` carries the alias, output fields are renamed, `extras.static` has no band constants, `badge` is always null; a test runs `no_verdict.py`'s payload and schema checks on monitoring-scope responses for every op in `MONITORING_OPS` `payload_problems` checks every string value against `VALUE_WORDS` (checked on `main`), so in monitoring scope a series or group id that contains one of those words (e.g. `…:mvrv_rank`) is refused with 422 `series-not-allowed-in-scope`; such series stay on `/workbench`. |

## (g) Non-goals

Any label, score, rank, signal or backtest number on monitoring pages; retrospective diagnostics or event-study fans
on monitoring pages; Quant Mode layout below 1024 px; drawing tools; sharing workspaces between users (single owner);
syncing workspaces across devices other than through the API; a public endpoint.

## (h) Hard Exit Gate

| Gate | Test | Pass condition |
|---|---|---|
| S4-G1 Mode everywhere | `quant-mode-site.spec.ts` over the route inventory (incl. `/workbench`) at 1440 px, Paper and Dusk | `q` toggles on every route; first paint in the stored mode (no attribute flip after hydration); `?quant=1` applies for the tab only and leaves `pt.quantMode` unchanged; CLS < 0.1. |
| S4-G2 Never unmounted | same spec + `freshness-coverage-guard.test.ts` | In both states every route has `AppNav`, `<FreshnessStrip />`, each `<ChartStatus />` in the DOM; any `role="alert"` stays visible; a forced overdue state shows its text in Quant Mode. |
| S4-G3 Keymap | `keymap-site.test.ts`, PT `keymap.test.ts`, PT E2E | Section bindings shadow site bindings; one `keydown` listener per document; all PT key tests green unchanged; `shift+` combos; single keys off in text fields, dialogs and when switched off; no registered key without an action. |
| S4-G4 Monitoring scope (API) | `test_quant_monitoring_scope.py` | For every op in `MONITORING_OPS` on a fixture series: the monitoring response passes `no_verdict.py` schema and payload checks, has no band constants and alias names only; every op outside the set ⇒ 422 `op-not-allowed-in-scope`; a series id containing a `VALUE_WORDS` word ⇒ 422 `series-not-allowed-in-scope`; `scope` omitted ⇒ monitoring. |
| S4-G5 Monitoring scope (web) | `research-query-scope-guard.test.ts` | `research-query.ts` imported only under `web/app/{workbench,research,backtest}/`; fails red on a planted import from a monitoring page; no monitoring module imports `web/app/workbench/**`. |
| S4-G6 Band-free | `transform-dock.spec.ts` on `/regime`, `/onchain`, `/perp`, `/pair-trading/pair` | With `z` and `p` active: zero price lines and zero shaded areas created in the overlay panes (library call spy); the same keys on `/workbench` draw bands; keys `h`, `c` and `b`-retrospective absent from the key list on monitoring pages. |
| S4-G7 Labels | `test_perp_label_scope.py`, `perp-label-scope.spec.ts` | Unchanged and green, as both stand on `main` since PR #355 (it repaired the browser test and moved one of its tests to the unit tests); no new allowance. |
| S4-G8 Workspaces | `test_workspaces.py` | Create, list, get, update, delete; stale `expected_revision` ⇒ 409 with the current document; body > 32 KiB ⇒ 413; 201st ⇒ 409 `limit`; monitoring route with a non-monitoring op ⇒ 422; atomic write (a killed write leaves the old file); no network (`deny_network`). |
| S4-G9 Workspace round trip | `workspaces.spec.ts` | Save on `/workbench`, reload, open from the palette ⇒ identical panes, transforms and range; a removed series shows as missing, the rest draws. |
| S4-G10 Accessibility | axe in both modes, Paper and Dusk | 0 serious/critical on every inventory route; dock buttons have names and `aria-pressed`; palette passes the PT combobox tests. |
| S4-G11 No regressions | full web vitest + Playwright (incl. PT E2E, layout spec at 1440/1024/375) + full api suite | Pass counts ≥ baseline; no overlap findings in the layout spec in either mode. |

## Open questions

**Owner decisions (j, 22-12-26): S34-Q1 to S34-Q5 all A**, as recommended (brief
`briefs/steps-3-4-open-decisions_21-12-26.md`): Q1 monitoring statistics = the Step 4 (c) set, band-free and
`no_verdict.py`-compliant; Q2 ids with a banned word refused in monitoring scope, kept on `/workbench`; Q3 `?quant=`
is tab-only; Q4 `/workbench` is one rail entry after "System"; Q5 no Quant Mode layout change below 1024 px. Nothing
is open for the owner. Design calls made here: `?quant=` is tab-only; site `g` chords avoid PT's `s`, `p`, `t`; Fisher
intervals are drawn as two lines (an estimate's interval, not a threshold zone); `*_rank` series are not dock targets on
monitoring pages.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Update call | `PUT` became `POST /api/workspaces/{id}`. The API allows only GET, POST and DELETE from the browser, and `test_main_cors.py` asserts that PUT is refused. `api/main.py` and that test stay unchanged. |
| `g` keys | Assigned for the five later routes in (b). `keymap-site.test.ts` checks that every route in the (b) table has exactly one chord, that no chord repeats, and that a new top-level page without a chord fails. Sub-pages have none by design: `/pairs/{a}/{b}`, `/pair-trading/pair`, `/pair-trading/timeline`. |
| Rail height | 15 links of 44 px plus the logo and theme switch are about 790 px, more than a 768 px high window. `.app-rail` already has `overflow-y: auto`, so it scrolls. The layout spec adds one check at 1024 x 768: the last link and the theme switch can be reached by scrolling and by keyboard, and the active link is scrolled into view. `/system/operator` is linked from `/system`, not from the rail. |
| Second audit: delete call | `expected_revision` is a query parameter. |
| Second audit: data folder | `workspaces/` is in the ops c4 list, so the API can write it on the laptop. |
| Step Q (approved 23-12-26): rail | This step puts `/workbench` after System, as approved (S34-Q4). Step Q phase Q-2 later moves it to the group Research (Q-D2). |
| Step Q (approved 23-12-26): 28 px line | (a)3 stays as it is in this step. After the owner's yes at the preview of Q-2, the line also holds the name of the page and the status in words. |
| Step Q (approved 23-12-26): new pages | This step adds no page, so it has no page question of its own. The dock and the 28 px line take their place from the main surface of the page they stand on. |
| Step V (approved 23-12-26) | One entry in the site palette, only while the editor of the direction model is open: "Add an input". `/research/direction` is a tab of `/research` and gets no chord of its own. |
