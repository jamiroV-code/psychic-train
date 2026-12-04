---
name: reference:screener-equities-comparison-execution
description: Explicit execution consent, frozen ownership and integration sequence for the validated comparison plan.
date: 2026-11-27
feature: charting-indicators
metadata:
  node_type: memory
  type: reference
---

# Execution dispatch

Owner command: `enter execute mode`. This authorizes implementation of the selected plan, not publication, deployment, real-service restart or unapproved live-provider requests.

Selected plan: `screener-equities-comparison_PLAN_27-11-26.md`, Gate PASS, outer-pvl; accepted corrections and independent closure recorded in cycle001 report/results.tsv. This is the only selected plan. No new plan is inferred from other active tasks.

Preflight observed branch `claude/w8d3-local-x-config`, HEAD `2df12546ed6f6fc724ea02048c7a85e331a9efb8`, staged0/unstaged31/untracked7. Owner attention/X/harness changes remain untouched. Existing unrelated worktrees are not reused. Source workers use tool-created isolated checkouts; successful scoped changes auto-apply under the configured isolation behavior. No parent branch/index mutation or remote publishing is authorized.

## Strategy

Signals S2/S3/S6/S7=4/7. Keep one sequential integration owner. Initial source domains may run concurrently only because their interfaces and file ownership are frozen below; dependent UI/proof work follows their actual exports. At most3 active implementation workers. Skip tests/build/lint/formatters until integration, then exact plan gates plus independent EVL/review.

| Option | Assignment calculation | Decision |
|---|---|---|
| Sequential integration |3 frozen source assignments, then2 UI and2 proof assignments, then1 independent tester+1 reviewer=9 planned invocations | Selected ownership/order; independent initial domains can overlap |
| Unrestricted parallel |7 source/UI/proof assignments plus2 gates=9 | Rejected: shared interfaces and callers need sequencing |
| Workflow |3 ordered waves plus2 gates,9 assignments | Valid scheduling mechanism, no extra phase authorization |
| Agent team |3 specialists x3 rounds=9 assignments | Live coordination is unnecessary; parent integrates |

Counts are dispatch estimates, not fees or evidence of completed work. No count guard triggered; bounded fixes must remain within the approved scope. All code/build work uses configured riper-opus, no fallback/model override. Read-only review uses configured non-execution roles.

## Initial disjoint ownership

### ExecuteEquityData

Owns API source/model/native acquisition/refresh/calendar contract: data equities_hyperliquid/equities_instruments/equities_prices(rename fallback)/equities_refresh/equities_calendar/lse_adapter; analytics equities_board/screener_board/chart_health; models/screener; routers equities/screener; pyproject/uv.lock; web/lib/types/screener. Optional _common.ps1 change is comment-only LSE key meaning. No marker/main/island/React/test/seed ownership.

### ExecuteMarkerResource

Owns new marker data/model/router, api/main registration/comment, new web marker types/API client, surgical .gitignore marker patterns, new marker data/router tests. It must preserve existing owner ignore hunks and never touch real marker/watchlist/layout files. No existing layout or data/island/UI ownership.

### ExecuteChartCore

Owns simple-lines/entry/new comparison-lines and live-props only if needed; island-loader/use-simple-lines/chart-viewport/btc-leg-lines; new geometry/number-format/initial-range/end-label helpers. Renderer styling stays in owned Svelte profile. No React/globalCSS/API/tests ownership.

Frozen source interface semantics are the selected plan's Public Contracts and Validate Contract; the shared dispatch payload adds concrete interoperable type/export shapes, not a new API or requirement. SourceInfo/health/cash_sessions retain honest null/unknown states; marker client exports authority/create/delete and typed errors; chart props distinguish profile,axisKind,initial/linked range,shared data/navigation extents and stable marker identities.

## Dependent ownership to dispatch after source exports

- Board/UI owner: ScreenerBoard/CoinGroup/CoinActions/CoinPanel, ChartStatus(rename old caption), freshness/variant/API board client/equities strip helpers and global UI styles. Own board loading/races/common ranges/Regroup/status; no renderer or provider/drilldown file conflicts.
- Chart/provider UI owner: MiniChart/RSI/BTC/spaghetti wrappers, DrillDownView, marker provider/control, actual equities composition and screener page; spaghetti helper if obsolete format exports need removal. Own exact marker/source-session composition and independent chart navigation; no Board/globalCSS/data/island conflicts.
- API proof/harness owner: existing affected API tests/fixtures/conftest, both seeders, daily_gap_e2e and its new guard test. Marker tests may transfer only after marker source worker finishes. Real SDK/worker/cache/route/process behavior, no forwarding echoes.
- Web proof owner: affected Vitest/Playwright tests and shared fixture configuration/config. Preserve actual rendering/Canvas-DPR/navigation assertions while migrating comparison/clock/Regroup expectations. Test selectors measure behavior, not source wiring.

Resolve a true shared-file conflict through the parent before editing, not by overwriting another worker's changes. Integration does not ship a partial source/schema/frontend cutover.

## Verification and limits

Exact A/M/W/T/B1/B2/H remain in the selected Validate Contract. Source workers author complete code/tests but skip mid-flight checks; execution gate agents run once after integration, independent EVL reruns the same gates. No app runtime pass, real provider availability or production-device behavior has been established yet. Required external checks need separate explicit point-of-risk consent. Root/deploy usage and durable-marker backup documentation follow smoke proof. No source stubs, fake fallback, old alias, hidden gap or false pass is acceptable.

## Runtime role clarification

The first three isolated source assignments stopped before source edits because they interpreted the role name as a literal historical model ID. Current tool mapping dispatches `riper-opus` to the configured SLOW runtime `anthropic/claude-fable-5-2`; that is the expected authorized execution role, not an unavailable model or fallback. The same selector was redispatched as RunEquityData/RunMarkerResource/RunChartCore with this clarification. No model setting, override or provider route was changed. Initial attempts wrote reports only; source ownership is unchanged.
