---
name: context:big-upgrade-map
description: "Big upgrade on one page: build order, which spec file each step needs, which decision its first PR records, and how to read a spec without loading the whole set."
keywords: big upgrade, step order, spec, handover, r1, lakehouse, catalog, backtest, validation, firewall, discovery, execution, nautilus, rollout, portfolio, laptop, direction model, cleanup, momentum
date: 24-12-26
---

# Big Upgrade Map

**Status: Step R phase R1 built (D-48 and D-50 recorded, `retirement-ledger.md` created); Step Q E-1 PR 1 merged; Step V phase V-0a (option marks) built; DuckDB pin on 2.0.1 LTS, the PR that comes before Step 1. The owner says "go" for each step; no new PLAN without the owner's approval.** This page is a pointer. When it and the handover differ, the handover wins: `quant-upgrade-handover_14-12-26.md`, sections 0 to 7 (sections 8 to 17 are history).

## Read a spec cheaply

The specs are not on `main`. All of them together are about 2.5 MB; one is 6,000 to 46,000 tokens. Read the row below, then only that step's spec, by section:

```
git fetch origin claude/quant-step1-specs
S=origin/claude/quant-step1-specs:process/research/specs
git show $S/<file> | grep -n '^#'          # the sections
git show $S/<file> | sed -n '<from>,<to>p'  # only the ones you need
```

Two files are never needed for a build: `momentum-factor-research-source_14-12-26.md` and `../quant-platform-roadmap.md`.

## Build order

| # | Main line | Beside it | First PR records |
|---|---|---|---|
| 1 | Step R, phase R1 | nothing | D-48 |
| 2 | Step 1 + MF-1b | R2, R3, O-0, MF-2a, V-0 | D-39; D-44 (MF-2a); D-49 (Step O) |
| 3 | Step 2 + MF-3 + S34 | O-1, then R4a; MF-2b | - |
| early Q | Step Q, E-1 and E-2, at the latest before Step 3 | any earlier row | D-51 |
| 4 | Step 5 + MF-4 | Step 3, then 4; O-2 | D-40 |
| 5 | Step 6 + MF-5, MF-6 | O-3, V-1 | D-52 (V-1) |
| 6 | Step 7 + MF-7a | Step 9, V-2 | D-41 before Step 7 EXECUTE; D-42 (Step 9) |
| 7 | Step 8 + MF-7b | Step 10; V-3 to V-5 after a second go | - |
| 8 | Laptop cutover (ops), may be earlier | - | D-43, D-45 |
| 9 | Step 8A | R4b, R5, O-4 | D-46 |
| 10 | Step 11, then 12C | - | - |
| 11 | Step Q, the rest | - | - |
| 12 | Step C | - | - |

Steps 12A and 12B (D-47) wait until the owner trades again. V-0a (option prices) may start any time after its own go. D-50 was recorded by R1, which also created `retirement-ledger.md`; later PRs add their rows to it.

## Which file

| Step | File in `process/research/specs/` |
|---|---|
| Decisions D-39 to D-52, exact text | `governance-d39-d42-draft.md` (D-43 in the ops spec, D-49 with Step O) |
| R | `step-R-data-reliability-layer-spec.md`; R1 PLAN: branch `claude/project-thread-qzpjxr`, `process/features/data-reliability/active/step-r-r1-audit_22-12-26/` |
| O | Branch `claude/project-thread-war057`: `step-O-site-operator-spec-r2.1.txt`, then `-r2.3-amendments.md`. Then `step-O-audit-amendments_22-12-26.md` from `claude/quant-step1-specs`, which is the newest. Later files win |
| 1, 2, 3, 4 | `step-01-bitemporal-lakehouse`, `step-02-catalog-transforms`, `step-03-synced-chart-stack`, `step-04-quant-mode-workspaces` (each `-spec.md`) |
| 5, 6, 7 | `step-05-backtest-engine`, `step-06-validation-cpcv-dsr`, `step-07-ai-firewall-dsl` |
| 8, 8A | `step-08-ai-discovery-dossiers`, `step-08a-research-agent` |
| 9, 10, 11, 12 | `step-09-execution-core-allocator`, `step-10-nautilus-hyperliquid-paper`, `step-11-live-rollout-tca-decay`, `step-12-portfolio-trade-tracking` |
| V, Q, C | `step-V-direction-model`, `step-Q-ui-craft-and-verification`, `step-C-repository-cleanup` |
| ops, MF | `ops-linux-laptop-server-spec.md`, `momentum-factor_SPEC_14-12-26.md` |

## How a step is built (D-53)

1. **One builder.** One session reads the spec and the code, writes the plan and builds the step, without helper agents. If it runs out of room, a new session continues from the plan and the branch.
2. **Plan check, before the build.** A fresh session that did not write the plan compares it with the spec and today's code, and writes the validate-contract with its `Gate:` line. The builder repairs the plan until the gate is PASS.
3. **Code review, before each merge.** Another fresh session, which built no part of the step, reviews the PR's exact head and runs the contract's tests itself. This is the EVL run and the independent review of the merge gates. The builder fixes every finding; the reviewer checks those fixes.
4. **Outside review.** The owner's outside agent also reviews Step 1, Steps 5 to 7 and Steps 9 to 11.

**Outside facts (owner 25-12-26):** whenever a version, limit, term, API behaviour or method would help, the session writes a Gemini Deep Research prompt itself and hands it to the owner, without waiting to be asked (primary sources, dates, UNVERIFIED marks). The result goes through a change note that the other app judges.

The owner's two approvals stay: one to write the plan, then ENTER EXECUTE MODE. Phases, merge gates and the model policy stay too; the builder skips the strategy comparison, which only chooses between helpers. A reviewer gets the spec, the plan and the PR, not the builder's reasoning, and changes no code.

## Every build PR

- Appends its decision to decisions.md, word for word from the governance file, and moves its row in north-star.md from "approved, not built" to "in force".
- Updates row P18 and current-state.md, within the D-12 sizes.
- Adds a row to retirement-ledger.md, next to decisions.md, for anything temporary. The first such PR creates the file (Step C, section (d)).
- A step that adds a page names its question, main surface and budget file in its PLAN (D-51).
- Re-reads the code it touches: the specs were checked against `f6bd9a94` and are not re-synced after each merge.
- Shows no strategy return on real prices, nor one per market state, before Step V's campaigns have run. Writes "calculated" and "confirmed" as two different things (D-52).
