# Task ID

execute-marker-resource — RFC-3 / accepted P07–P08; RunMarkerResource.

# Outcome

Production resource/client and owned tests authored; review status only. Not integrated or verified. Report filename follows Main's collision-avoidance instruction; the earlier blocked report is intentionally untouched.

# Summary

Independent version-1 marker file with process-local serialized read/CAS/mutation, same-directory temp/flush/fsync/replace publication and no recovery/reconciliation/reset/unlink. Missing reads return revision 0 and no markers without writing. Invalid/unreadable/unknown-version storage fails closed. Successful mutation alone publishes incremented revision; targeted last deletion retains empty authority and revision.

Paths resolve at call time: SCREENER_CHART_MARKERS_PATH, otherwise chart_markers.json beside watchlist._resolve(None). This is irreplaceable user state requiring backup, not regenerable cache. No distributed/multi-worker locking claim. Failed unpublished temp files deliberately remain and are ignored at the default location.

DTOs: ChartMarker {id,timestamp,label}; ChartMarkerCollection {revision,markers}; ChartMarkerCreate {revision,wall_time,zone,fold?,label?}. IDs are canonical UUIDs; persisted timestamps are exact UTC milliseconds. Inputs with finer precision, offsets, invalid folds, unknown fields, invalid/non-safe revisions or invalid Unicode are rejected. Optional fold/label must be omitted rather than null. Labels have 128 Unicode-code-point maximum; retained markers have 128 maximum without eviction. Revisions are bounded to JavaScript safe integers for exact cross-language CAS.

GET /api/chart-markers; POST same path; DELETE /api/chart-markers/{id}?revision=N. Mutation streams are capped at 4096 actual bytes before UTF-8 decoding, JSON parsing or model allocation; Content-Length is not trusted. DELETE revision is canonical decimal and stale revision precedes ID lookup. Structured errors: revision-conflict (409/current), marker-limit (409), marker-not-found (404), storage-unavailable (503), ambiguous-local-time (422/choices), nonexistent-local-time/invalid-fold/invalid-local-time (422), validation errors (422), body-too-large (413). Fold choices expose fold/offset_minutes/exact UTC timestamp; zoneinfo round-trip validates Brussels/UTC occurrences without snapping.

TS exports: getChartMarkers(), createChartMarker(input), removeChartMarker(id,revision), ChartMarkerApiError with status/code/current/choices/fields. Existing API base and 10-second timeout convention reused; no-store GET and structured error normalization avoid object-to-string messages. No automatic conflict replay.

Scenario focus: critical corruption/failed publication/CAS races; high fold/gap/precision, strict revisions, Unicode/body/capacity boundaries and fresh-process persistence. No new authentication, accounts, retention policy or provider behavior.

# Files changed

- NEW api/data/chart_markers.py
- NEW api/models/chart_markers.py
- NEW api/routers/chart_markers.py
- api/main.py — router import/registration and comment only; startup/CORS options untouched
- NEW web/lib/types/chart-markers.ts
- NEW web/lib/api/chart-markers.ts
- .gitignore — default marker JSON and atomic temp patterns only, retaining existing hunks
- NEW api/tests/data/test_chart_markers.py
- NEW api/tests/routers/test_chart_markers.py
- This task-local report.

Checkout: C:/Users/jamir/.omp/wt/tf1134f7ad/m. Branch created: claude/comparison-marker-20261127. Tool-managed isolated-worktree application is expected; Main remains integration owner.

# Commits

None. No staging, publishing, PR, merge or parent branch/index mutation.

# Tests run

None, as explicitly required. No builds, lint, formatters, provider calls or production startup.

# Tests NOT run

Authored tests cover missing/no-write state, stable exact UTC/UUID authority, last deletion, folds/gaps/precision, failed replace preserving bytes, corrupt/version/strict-revision rejection, concurrent final-slot CAS, capacity rejection and deletion freeing capacity, fresh Python/FastAPI/TestClient process reading retained authority, actual/chunked/false-Content-Length/multibyte/exact body boundaries, no extras, strict POST revisions, canonical DELETE revisions and stale-before-ID precedence.

Main's post-integration gates: UV_FROZEN=1 uv run --project api pytest api/tests/data/test_chart_markers.py api/tests/routers/test_{chart_markers,layout,equities_layout_router}.py -q; web pnpm exec tsc --noEmit --incremental false. Remaining W/B1/B2/H and independent review belong to integrated acceptance, not this slice.

# Deviations

Actual report uses execute-marker-resource-code_REPORT_27-11-26.md per Main's instruction to preserve the earlier untracked blocked report. No subagents (worker contract); no LSP tool exposed, so no existing exported Python interfaces were changed. Optional-field null rejection and safe-integer revision ceiling keep the frozen TS creation/CAS types exact.

# Blockers

None for this owned implementation. Runtime/test acceptance remains explicitly unexercised.

# Follow-up

Main integrates the exported resource/client into the UI/provider slice, runs the assigned gates after integration and obtains independent review. This report does not claim the whole marker feature or any browser behavior verified.

# Context cost

Read the execution contract, assigned selected-plan content, scenario skill and scoped watchlist/model/router/client/main/ignore conventions. No repository-wide exploration, provider access or orchestration.
