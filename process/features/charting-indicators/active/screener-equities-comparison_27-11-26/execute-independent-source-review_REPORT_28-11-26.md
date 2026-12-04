# Independent source review — changes required

Reviewer: ReviewComparisonSource (`reviewer`), independent read-only task. Parent transcribed the returned report because the reviewer's enforced tool policy disallows filesystem writes. No tests/builds/provider requests were run. This is not a runtime PASS.

## Blocking findings

### P1 — Register the marker router in the actual application
Location: api/routers/chart_markers.py:15; api/main.py registration list114–126. Confidence1.00.
The new router is not imported/mounted in main. Client GET/POST/DELETE /api/chart-markers cannot reach the resource. Smallest remedy: import and register in the real app, then prove actual-app CRUD behavior.

### P2 — Retire unreachable native snapshot files
Location: api/data/equities_hyperliquid.py:161–166. Confidence0.99.
Every interval refresh writes a UUID-named full-history parquet; publication only replaces ticker.json and cleans its JSON temporary. Superseded/unpublished frames accumulate. Five intervals at900s creates up to480 full snapshots/ticker/day. Remedy: retire only operation-owned/unreachable generation artifacts after safe publication/read completion; preserve legacy and unrelated files.

### P2 — Preserve alternating BTC band colors
Location: web/islands/comparison-lines.svelte:114; globals.css1077–1081. Confidence0.99.
SVG rectangles use currentColor, while established tint classes set CSS background, not SVG fill. BTC compact rendering loses alternating leg colors. Remedy: use existing tint colors through SVG fill with established visual parity.

### P2 — Keep focus identity independent of pointer identity
Location: web/islands/comparison-lines.svelte:88–94. Confidence0.98.
Single owner slot is overwritten by pointer while a tag remains focused. Focus A, hover B, leave B clears identification without A blur; same occurs hover/leave A. Remedy: independent focus/pointer ownership with explicit precedence/restoration, preserving touch exits.

### P2 — Carry secondary acquisition failures into health
Location: api/data/equities_prices.py:121–132 (_secondary). Confidence0.94.
Secondary snapshots always have empty outcomes. Existing equities_refresh._source_due contains failures but facts/_chart/chart_health do not receive them. Retained calendar-current LSE/reference data can stay green after failed acquisition. Remedy: propagate existing source-specific evidence, not a parallel status system.

## Additional observations
Manual/session-open/session-close/BTC-boundary marker lines have identical stroke/dash/opacity in comparison-lines.svelte116. IDs differ but visible distinction/density remains for rendered review. Store/model/router source has body bounds, strict revisions, CAS-before-ID, DST and failure-preserving replacement; these source observations do not prove mounted API behavior.

## Unverified gates
A/M/W/T/B1/B2 and authorized hybrid/visual proof remain outstanding, including publication failures, worker/calendar/races, markers, actual LayerChart geometry/DPR/rails/input ownership, empty-y and Narrative/BTC parity.

## Decision
Changes required. Overall correctness: incorrect until fixes and exercised acceptance evidence. No overall PASS or permission to publish/deploy.
