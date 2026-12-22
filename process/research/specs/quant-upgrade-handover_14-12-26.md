---
name: handover:quant-platform-upgrade
description: "Start here for the quant platform upgrade (Steps 1-11, governance D-39..D-45, momentum factor): what it is, step order, where every file lives, decisions, open items, rules."
date: 14-12-26
---

# Handover: quant platform upgrade (Steps 1-11 + governance)

Written 14-12-26, 16:00 Brussels. Repo `jamiroV-code/psychic-train` (public), owner j. Nothing of the upgrade is built
yet: every document below is a validated spec. No PLAN, no code. Read the repo's `CLAUDE.md` first.

## 0. Sequencing and status (read this first)

1. **The narrative and Pair Trading sections finish first.** The quant upgrade waits for them.
2. **Only after that are the Step 3 and Step 4 specs written.** They have no spec yet, on purpose.
3. **The full step plan is not ready yet and is not final.** The order in section 2 is the current draft; it will
   change once Steps 3-4 are specified and narrative and Pair Trading are done.
4. **(Lifted 21-12-26 for MF-1a, Step 12A/12B and the Steps 3-4 specs; see section 4.) Until then, the quant work is spec-only:** keep the specs, governance draft and README in sync (section 7).
   No spikes, no code, no PLAN, no builder brief or WORKER envelope, unless j asks for it.
5. Section 5 lists what comes first **once building starts**. It is not a to-do for now; ask j before any of it.

## 1. What the upgrade is

It turns the site from a market tracker into a solo-quant research, backtest and Hyperliquid execution platform. It
follows the owner's research roadmap ("Institutional Quantitative Engineering Roadmap for justowling", 09-12-26),
at `process/research/quant-platform-roadmap.md` on every spec branch (not on `main`). Every step goes through RIPER-5 (`process/MASTER-PLAN.md`): RESEARCH > INNOVATE > PLAN > PVL >
EXECUTE tests-first > EVL > owner preview > merge.

## 2. Step order and status

There is no separate step-plan file, and the full step plan is not ready or final (section 0). The draft order lives in each spec's `status:` line ("Depends on ...") and in the
governance draft. Every spec is VALIDATED-DRAFT (PENDING POST-MERGE SYNC), no PLAN, no code.

| Step | What | Spec (rev) | Depends on |
|---|---|---|---|
| G (governance) | Governance D-39..D-42 (+ D-44, D-45) | `governance-d39-d42-draft.md` (r3 + syncs) | owner approval of each D |
| R (data reliability) | Self-healing feeds: audit before write, second sources, deterministic repair, 0 USD LLM diagnosis then Draft PRs | `step-R-data-reliability-layer-spec.md` (r3.1, validated) | D-48; phase R1 before Step 1 |
| 1 | Bitemporal lakehouse (DuckDB + DuckLake, ALFRED, deep OHLCV, research worker) + addendum A3 (momentum data) | `step-01-bitemporal-lakehouse-spec.md` (r5) | D-39 |
| 2 | Series catalog + causal transforms (+ MF-3) | `step-02-catalog-transforms-spec.md` (r3) | Step 1, D-39 |
| 3 | Synced chart stack: site-wide epoch bus, Lightweight Charts v5 N-pane stack, `/workbench`, island live props, per-route bundles | `step-03-synced-chart-stack-spec.md` (r1.2, validated; owner decisions 22-12-26) | Step 2 (+ addendum S34), D-40 |
| 4 | Site-wide Quant Mode, site keymap and palette, transform dock (band-free monitoring subset), `/api/workspaces` | `step-04-quant-mode-workspaces-spec.md` (r1.2, validated; owner decisions 22-12-26) | Step 3, Step 2 S34, D-40 |
| 5 | Backtest engine, perp realism (+ MF-4 `xs_factor`) | `step-05-backtest-engine-spec.md` (r3) | Step 1 (+ `lake_perp_mirror`), D-40 |
| 6 | Validation: CPCV, DSR, PBO, trial ledger, `/backtest` (+ MF-5) | `step-06-validation-cpcv-dsr-spec.md` (r2.2) | Steps 1, 2, 5, D-40 |
| 7 | AI firewall (three zones) + causal DSL (+ MF-7a) | `step-07-ai-firewall-dsl-spec.md` (r2.1) | Steps 1, 2, 5, 6, D-41 |
| 8 | AI discovery + dossiers (+ MF-7b) | `step-08-ai-discovery-dossiers-spec.md` (r2.1) | Steps 1, 2, 5, 6, 7, D-40, D-41 |
| 8A | Autonomous research agent (scheduled controller, Zone-1 inspections, rationed Zone-2 nominations, placebo, capped paid LLM spend) | `step-08a-research-agent-spec.md` (r1.3, draft, owner audit applied) | Steps 1, 2, 5, 6, 7, 8, D-40, D-41, D-46 |
| 9 | Execution core + allocator, `api/execution/` (+ MF guard) | `step-09-execution-core-allocator-spec.md` (r2) | Steps 1, 5, (6), D-42 |
| 10 | NautilusTrader + Hyperliquid paper/testnet soak | `step-10-nautilus-hyperliquid-paper-spec.md` (r2) | Step 9, D-42 |
| 11 | Micro-live rollout, TCA, decay monitors | `step-11-live-rollout-tca-decay-spec.md` (r2.1) | Steps 9, 10, D-42 |
| 12 | `/portfolio` trade tracker: account archive by address, round trips, % PnL, NAV, journal, CSV import, EUR export (12A/12B); exec join (12C) | `step-12-portfolio-trade-tracking-spec.md` (r1.1, draft) | 12A/12B none; 12C Steps 9-11; D-47 approved |
| ops | Single Linux laptop production host (D-43, D-45 heartbeat) | `ops-linux-laptop-server-spec.md` (r2.2) | spikes; amends D-42 and Step 11 |
| MF | Momentum factor, slices MF-0..MF-7 woven into Steps 1, 2, 5-9 | `momentum-factor_SPEC_14-12-26.md` (r1.2), sequencing in its section 14 | D-39, D-40, D-44 |

## 3. Where every file lives

**GitHub (source of truth).** Folder `process/research/specs/` on each of these 11 branches. All carry the same full set
(tree `a0856fd0` before this handover was added), with `README.md` as the index:
`claude/quant-step1-specs`, `claude/quant-step2-catalog-spec`, `claude/quant-step5-backtest-spec`,
`claude/quant-step6-validation-spec`, `claude/quant-step7-ai-firewall-spec`, `claude/quant-step8-ai-discovery-spec`,
`claude/quant-step9-exec-core-spec`, `claude/quant-step10-nautilus-hl-spec`, `claude/quant-step11-live-tca-decay-spec`,
`claude/ops-linux-laptop-server-spec`, `claude/momentum-factor-spec`.
The folder holds the 9 step specs, the governance draft, `narrative-sync_14-12-26.md`, the momentum spec, the owner's
momentum research (`momentum-factor-research-source_14-12-26.md`), the ops spec and this handover. One level up,
`process/research/quant-platform-roadmap.md` is the owner's roadmap.

**Other workstreams' handovers** are on branch `claude/handover-docs-14-12-26`, index `process/handovers/README_14-12-26.md`.

**Project files (old project, copies synced to GitHub on 14-12-26):**
- `quant-platform-step{1,2,5,6,7,8,9,10,11}_09-12-26/` : one spec each; step 1's folder also holds
  `governance-d39-d42-draft.md`, `narrative-sync_14-12-26.md` and this handover.
- `momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`; `ops-linux-laptop-server_10-12-26/ops-linux-laptop-server-spec.md`.
- The roadmap upload: `uploads/hearth/6b0b8f14-f18f-4757-aa3f-057fc3580b4f`, pushed 14-12-26 as
  `process/research/quant-platform-roadmap.md` on all 11 branches. Steps 3-4 must be specified from its section 4 and Phase 1.
- Momentum validator review r1.2: `uploads/hearth/68dbdcb7-...`; handover brief `feedback1.md`: `uploads/hearth/e6cd8ca1-...`.

## 4. Decisions made and still open

Made (all 14-12-26): momentum Q2-Q9 all as recommended (Q2 A `/research/momentum`, Q3 A 4h grid, Q4 A funding columns,
Q5 A, Q6 A early capture, Q7 A Binance USD-M validation, Q8 B no blended score, Q9 A); **D-44 approved** (record in
`decisions.md` with the MF-2a PR). Ops Q1 = B (one Linux laptop runs P3 and P4*). Narrative class 4 items: "apply all
three" (S1-07, S1-08, S8-04; see `narrative-sync_14-12-26.md`).

Decided 21-12-26 (owner decisions brief, `briefs/big-upgrade-open-decisions_21-12-26.md` in the project files):
D-39, D-40, D-41, D-42, D-43, D-45 and D-48 approved, with syncs in their status lines (D-40: band-free statistics that
pass `no_verdict.py`, monitoring pages = every route except `/backtest`, `/research/*`, `/workbench`; D-41: provider
clause aligned with D-46). Steps renamed: governance = Step G, data reliability = Step R. Timing: MF-1a (archive-only
Hyperliquid capture) and Step 12A/12B (fill archive by public address) start now as small isolated PRs, because
Narrative P5 merged 20-12-26 (#316); Steps 3-4 specs are written now, before Step 2 PLAN.

Still open (owner actions only): Step R S1 reachability probe on the PC; Gemini limits in AI Studio; narrative sign-off
for the Gemini host; laptop, NVMe and router mini-UPS purchase; router and Tailscale ACL settings; Step 10 testnet
deposit; Step 12 addresses and CSV venues.

## 5. First actions once building starts (not now, see section 0; ask j first)

1. **MF-0 step-zero spikes** (report only, cloud machine, not the 8 GB PC).
2. **MF-1a: start recording Hyperliquid data early** (j's call on timing; the cost of waiting is below). Hyperliquid `candleSnapshot` serves only the last 5000 candles
   (208 days at 1h, 833 days at 4h) and hourly contexts (`metaAndAssetCtxs`: OI, premium, impact spread) have no
   history at all. Every day without capture loses 1h history for good. Do the day-one backfill (1d, 4h, 1h) to the
   archive, then archive-only forward capture (bars, all-perp funding, hourly contexts) at 300 weight/min, before the
   lake exists (Q6 = A, an early archive-only use of D-39). Momentum spec 4.1-4.3 and section 14.
3. Get D-39 approved, then Step 1 PLAN (with addendum A3 = MF-1b).
4. MF-2a ("Trailing returns" columns) lands with PT-UI-2 on the Pair Trading side; the `/equities` panel may go first.

## 6. Dependencies on other work

- **Narrative slice B** merged (PR #294, `1c6bb9fd`). Its 12-item recheck of the quant specs is **done and pushed**
  (commit "docs(specs): slice B recheck against merged 1c6bb9fd", 14-12-26 13:11 UTC, on all 11 branches). The patch
  `narrative-zero-cost-pipeline_08-12-26/quant-specs-sliceB-recheck_14-12-26.patch` is now history; do not re-apply it.
  Results: `narrative-sync_14-12-26.md`, section "Slice B merged".
- **Narrative P0** (zero-cost pipeline) is ready to build (PLAN in the same folder). When it merges, re-check the
  narrative-sync rows of Steps 1, 2, 5, 7, 8, 9 and governance against it. Handover: `narrative-zero-cost-pipeline_08-12-26/handover_14-12-26.md`.
- **Pair Trading finalization**: 8 class-2 tags still wait for it (S1-01, S1-10, S2-01, S2-04, S5-01, S5-03, S9-01,
  S9-02). Re-read `bar_store.py` (RETENTION, `_key`), `co_movement.py` :65-90 and :226-245, `pair_context.py:60`,
  `universe.py`, `sources.json` when it lands. PT-UI-1 (merged 14-12-26: PR #295, review fixes PR #296) added the section Quant Mode, keymap and epoch bus
  that Steps 3-4 must reuse. Handover: `pair-trading-handover_14-12-26/pair-trading-handover_14-12-26.md` (project
  files); the frozen timetable and UI specs were synced to Step 1 r5 on branch `claude/pair-trading-spec-sync-14-12-26`.
- `sources.json`: `hyperliquid-perp`, `binance-usdm`, `bybit-linear` are still `pending`. Steps 5 and 9 must gate the
  Hyperliquid mapping on that approval.

## 7. Standing rules from j

- **Sync rule:** any change that matters for the quant upgrade (Steps 1-11, governance) updates the affected step specs,
  the governance draft and the step order together, in the same piece of work, then pushes the updated documents to
  **every** branch in section 3 (`process/research/specs/`, plus the README index). Other threads (momentum, Pair
  Trading, ops, narrative) edit the same files: re-read the branch before writing, check all 11 branches share one
  specs tree, merge by hand and never overwrite their edits.
- Naming: `collected_at`, `backfilled`, `method`; never `first_seen`.
- $0 budget: no paid APIs, no live provider calls from tests, no secrets anywhere.
- Never push to `main`, never force-push; docs go on `claude/...` branches; merges only by PR with evidenced gates.
  CLAUDE.md or AGENTS.md changes need j's diff check.
- Never touch j's live checkout `C:\Users\jamir\Documents\my_site`. Read-only probes go through Remote Control from TEMP.
- Keep token use low: short replies, few subagents.

## 8. Addendum 15-12-26: Step 8A research agent

j uploaded the research "Autonomous Quant AI Agent Design" (15-12-26) and asked for a deep spec on top of Steps 7-8.
Result: `step-08a-research-agent-spec.md` r1.1 (draft, independent review applied) and draft **D-46** in the
governance draft. Owner direction 15-12-26: paid LLM use is allowed for research only, "as cheap as possible, the only
thing I will pay for besides the server laptop, don't overdo it" (default cap 5 USD a month). Open owner items: D-46,
the caps, strategist model, nomination rate (spec "Open questions"). Found while checking main: narrative P0's
`test_p0_guards.py` pins `SQLITE_CONNECT_ALLOWLIST` at 6 and `DUCKDB_CONNECT_ALLOWLIST` at 2; Steps 1, 6, 9 and 10
add openers, so their PLANs must raise those counts in the same change.

16-12-26: j reviewed r1.1 (verdict PASS WITH PATCHES: 3 CRITICAL, 4 HIGH, 1 MEDIUM). r1.2 applies them (see the spec's
review log for what was taken as written, changed, or not taken, and why). Defaults now: 2 cycles a day, 1 proposal,
1 inspection, budgets paced over 26 weeks, worst case 4.34 USD a month under the 5 USD cap. The ops umask defect
(API + worker on `state/research/`) exists without 8A and is noted in the ops spec. Open owner item: approve D-46.

18-12-26: j sent an audit of r1.2 (PDF; verdict: D-46 conditionally approvable, spec on hold until r1.3). r1.3
applies what held after checking it; the spec's review log lists what was not taken and why (the Groq limit-cut claim
is not on the live page, `reasoning_format` is unsupported on gpt-oss-120b, `agent_spend.json` is already `0644` on
main). j approved D-46 as drafted 18-12-26 (5 USD cap, 2 cycles a day; Groq Developer Plan not adopted). Next for 8A: PLAN
and builder brief only when j asks, after Step 8 merges.

## 9. Addendum 18-12-26: Step 12 `/portfolio` trade tracker

j uploaded "Justowling Trade Tracking Cockpit" (18-12-26) and asked to spec it into the quant upgrade ("the best way to
track all my trades, %pnl, etc in a clean/smooth UI"). Result: `step-12-portfolio-trade-tracking-spec.md` r1 and draft
**D-47**. Main change from the upload: the source is the owner's own Hyperliquid account read by public address (no
key), so every trade is tracked now, not only future exec trades; the exec ledger only annotates exec trades later
(12C). 12A/12B depend on no other step and should start early, because Hyperliquid serves only the latest 10,000
fills and 5,000 candles per interval. j chose Hyperliquid + CSV import (card 18-12-26). 19-12-26: j reviewed r1 (PASS WITH PATCHES) and approved D-47;
r1.1 applies the review (whole-account equity with backward anchoring, perps-only checks + spot lots, ledger key fix,
bucket/paging fixes, rollup, UI replay contract, 12C payload/idempotency). Not taken, with reasons in the spec's review
log: RFC 8785 (house canonical JSON kept), ops Bind paths (mysite-api already has ReadWritePaths=/var/lib/my_site).
No open owner item; PLAN only when j asks.

## 10. Addendum 19-21-12-26: Step R (data reliability) and validations

j asked (19-12-26) why feeds look switched off and for a self-healing data layer with an unsupervised repair agent on a
Groq key, at 0 USD. Gemini Deep Research → `step-R-data-reliability-layer-spec.md` r1, owner audit (PASS WITH MAJOR
PATCHES) → r2, spikes + inline validation → r3 (Gate PASS), decision renumbered D-48 (D-47 is Step 12) → r3.1. Owner
answers Q1-Q4 are in the spec (j). Local model dropped by j. Open: D-48, the S1 reachability probe on the PC (the cloud
container cannot reach providers; Bybit is limiting EEA access), narrative sign-off for the Gemini host, the names: governance is "Step G", data reliability "Step R" (owner, 21-12-26). 21-12-26: Step 8A (r1.3.1) and Step 12 (r1.1.1) validated against `main`
5f330572, both PASS (`validation-step08a-step12_21-12-26.md`). One-text list of every open decision for j:
project file `briefs/big-upgrade-open-decisions_21-12-26.md`.

## 11. Addendum 21-12-26: Steps 3-4 specs written

Written after Narrative P5 (#316) and Pair Trading (#331) merged and before Step 2 PLAN (owner decision 11). Both are
r1 DRAFT, not yet validated. They lock Step 2's catalog contract as **addendum S34** in the Step 2 spec (R1-R9: `scope`
field defaulting to monitoring, `MONITORING_OPS` with band-free aliases `standardized` and `share_below`, `ids` lookup,
`native_step_ms`, error codes, narrative and pair-trading inventory rows). Governance D-40's two `[ROADMAP CHECK]`
markers (`/workbench` scope, Quant Mode subset) are resolved by them. Validated the same day (one lean pass: 3 HIGH, 7 MEDIUM, all fixed; r1.1). Owner decisions S34-Q1..Q5 taken 22-12-26:
all A as recommended (brief `briefs/steps-3-4-open-decisions_21-12-26.md`); specs r1.2. Then Step 2 PLAN takes S34.
