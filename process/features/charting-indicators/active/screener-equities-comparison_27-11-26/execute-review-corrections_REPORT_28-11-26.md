# Task ID
FixComparisonReview — five independent production remedies, 28-11-26.

# Outcome
Production edits complete; review pending owner-authored regressions and parent-run isolated gates. No runtime PASS claimed.

# Summary
- Registered chart_markers.router in the actual FastAPI app without changing middleware or other registrations.
- Serialized native acquisitions per ticker with a separate refresh lock; retained the existing short ticker publication/read lock. After publication/read completion, cleanup considers only this operation's generated UUID paths and successfully loaded prior-generation-manifest frame paths, subtracting authoritative active references. No directory scan, legacy cleanup, history trimming, or unrelated-file deletion. Failed publication cleans operation-owned unpublished paths when authority is readable or the manifest does not exist; unreadable authority conservatively retains them. Publication exceptions propagate; cleanup failures are logged and returned as cleanup_errors without rewriting acquisition outcomes.
- Secondary snapshots now copy the existing source-specific refresh evidence into both supported interval outcomes. Existing facts/health consumers receive errors independently of calendar currency. A runtime import avoids module initialization cycles. Schedule exceptions preserve actual acquisition failure reasons and prior successful acquisition timestamps.
- SVG BTC bands now use the established series-1 12% / series-7 14% fills, without the prior extra SVG opacity. Manual annotations are solid/accented; session opens are quiet dotted lines; closes are quiet longer dashes; existing BTC boundaries retain the dashed axis treatment. Positions, identities, signals and band selection are unchanged.
- Focus, pointer and touch identities now retain independent ownership with monotonically ordered last-input precedence and restoration. Pointer leave and blur remove only their own ownership; cancellation restores focus; Escape clears ownership; outside touches clear touch ownership; hidden endpoints invalidate only affected owners. Identity remains presentation-only.

# Files changed

Durable-before-raise boundary: generated frame identity enters the operation-owned set before the atomic parquet writer is called. If that writer durably writes then raises, the interval records acquisition failure and retains its previous referenced frame; the newly written unreferenced artifact remains eligible for publication-finally cleanup. This is source behavior, not an exercised regression result.
- api/main.py
- api/data/equities_hyperliquid.py
- api/data/equities_prices.py
- api/data/equities_refresh.py
- web/islands/comparison-lines.svelte
- web/app/globals.css (existing narrow chart band/marker rules only)
- This report.

# Commits
None. No Git/index/branch/publication operations performed; direct parent integration assignment overrides earlier generic worker branch/PR wording.

# Tests run
None, as explicitly instructed. No builds, lint, formatters, providers or services run.

# Tests NOT run
Parent must run the frozen exact gates only after both proof owners land, in an isolated workspace. AuthorOfflineAPIProof owns actual-app marker CRUD, native lifecycle and secondary-health regressions; BuildWebComparisonProof owns mounted mixed-input, BTC band and marker-style regressions. Exercise publication failure with/without an existing manifest, partial acquisition success, retained full history, repeated refresh bounds, active-reader/overlapping-refresh safety, unrelated/legacy file survival, and cleanup failure reporting. Exercise source-specific failed acquisition despite calendar-current retained bars and successful recovery. Mounted input proof should cover focus A/hover B/leave B, focus A/hover A/leave A, blur, pointer cancel, Escape, outside touch and hidden-line exits, with unchanged range/geometry and rail exclusions. Rendered style proof should assert computed SVG fills and distinct quiet session/manual/BTC strokes. Existing A/M/W/T/B1/B2 gates and authorized visual/hybrid proof remain unrun; exact command definitions remain with the parent/proof owners rather than being invented here.

# Deviations
No tests/config/fixtures/seeders/Board/Card edits. No new framework, parallel status store or compatibility shim. Read the existing atomic parquet helper to confirm it owns its temporary-artifact cleanup; did not modify it.

# Blockers
No production implementation blocker. Runtime acceptance remains unverified.

# Follow-up
Integration seams: refresh_ticker signature unchanged; its return dictionary now includes cleanup_errors (list of owned filenames whose unlink failed). New equities_refresh.source_outcome(ticker, source) returns a detached copy of the existing scheduler evidence. All other wire/source interfaces unchanged. Cleanup deliberately retains files rather than guessing reachability when a failed publication leaves unreadable manifest authority. Parent reviews and runs the proof owners' regressions and frozen gates; no deployment authorization implied.

# Context cost
Scoped production/source-review/contract reads only; no repository-wide audit, subagents or verification runs.
