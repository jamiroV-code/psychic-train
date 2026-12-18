---
name: slice-2-quant-sync-row
description: Draft row for the governance draft's "Pair Trading sync" table, to apply when PR 298 merges
---
# Slice 2 quant sync row (draft, apply at merge of PR 298)

Target: `process/research/specs/governance-d39-d42-draft.md`, section `## Pair Trading sync (14-12-26)`, table
"Change on `main` | Effect here", one new row after the PT-UI-1 row. Quant sync rule: the same edit on all 11 spec
branches together, re-read the file first, then check the specs trees match
(`git rev-parse origin/<b>:process/research/specs`). Fill `<merge>` with the merge SHA.

| Change on `main` | Effect here |
|---|---|
| `GET /api/pair-trading/timeline/context` (Timetable v2 Slice 2, PR #298, merge `<merge>`): calendar tiles (1h ISO week, 4h month, 1d quarter) of the L1 context series (pair ratio, leg changes, standardised spread, BTC vs its 200-day average, share above average) and the L1b strip (`corr`, `vol-ratio`, `volume-relative`, `hedge-ratio`); pure numerics in `api/analytics/pair_trading/timeline_context.py` (`rolling_spread`, `rolling_corr`, `rolling_vol_ratio`, `rolling_relative`, `rolling_average_distance`) | No quant step reads it. L1b `corr` is Pearson on paired **simple** % returns over 20 or 60 days (`c_l`), so it is not Step 2's `fisher_corr` (log returns, Fisher-z CI) and S2-G8 parity does not cover it. A step that reuses `rolling_spread` (NaN-aware centred windows, `ddof = 1`, coverage `⌈0.8·N⌉`, `z_fit` same or prior, unit or OLS hedge) adds a parity test against it. |

After the edit: tell the momentum and narrative threads (standing rule).
