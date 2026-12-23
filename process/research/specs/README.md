# Quant upgrade documents (synced 23-12-26, step plan final, every spec checked against all the others)

Every quant step branch (`claude/quant-step*`), the ops branch and `claude/momentum-factor-spec` carry the **same full
set** of documents in this folder, so any one branch has everything. The working copies live in the project files;
this folder mirrors them as of 23-12-26. Step O's spec is on branch `claude/project-thread-war057`; its
audit amendments are here.

| Document | What it is | Step branch |
|---|---|---|
| `quant-upgrade-handover_14-12-26.md` | **Start here.** Handover: final build order, where every file lives, decisions, the owner's action list, standing rules; section 17 lists the corrections of the last full check | cross-step (all) |
| `../quant-platform-roadmap.md` | The owner's research roadmap (09-12-26): source of the step order; Steps 3-4 come from its section 4 and Phase 1 | cross-step (all) |
| `governance-d39-d42-draft.md` | Governance D-39..D-52: all approved (D-44 on 14-12-26; D-46 on 18-12-26; D-47 on 19-12-26; D-39..D-43, D-45, D-48 on 21-12-26; D-49, D-50 on 22-12-26; D-51 and D-52 on 23-12-26), Pair Trading sync | cross-step (all) |
| `narrative-sync_14-12-26.md` | History: Narrative slice A/B sync summary across the step specs | cross-step (all) |
| `momentum-factor_SPEC_14-12-26.md` | Momentum factor spec r1.2 (validated; Q2–Q9 decided; addenda in Steps 1, 2, 5, 6, 7, 8, 9) | `claude/momentum-factor-spec` + all |
| `momentum-factor-research-source_14-12-26.md` | The owner's momentum research (source of the spec) | `claude/momentum-factor-spec` + all |
| `step-R-data-reliability-layer-spec.md` | Step R (data reliability): self-healing feeds, write-audit-publish, second sources, 0 USD repair agent (D-48 approved 21-12-26); phase R1 before Step 1 | cross-step (all) |
| `step-O-audit-amendments_22-12-26.md` | Step O amendments A17 to A23 after the owner's audit (22-12-26), A24 for Step Q (23-12-26); read after r2.1 and r2.3 | cross-step (all) |
| `validation-step08a-step12_21-12-26.md` | Validation of Step 8A and Step 12 against main 5f330572 (both PASS); history, a few numbers were replaced on 22-12-26 | cross-step (all) |
| `step-01-bitemporal-lakehouse-spec.md` | Step 1 lakehouse (+ addendum A3) | `claude/quant-step1-specs` |
| `step-02-catalog-transforms-spec.md` | Step 2 catalog and transforms (+ MF-3, + S34 frontend contract from Steps 3-4) | `claude/quant-step2-catalog-spec` |
| `step-03-synced-chart-stack-spec.md` | Step 3 synced chart stack: site-wide epoch bus, Lightweight Charts v5 N-pane stack, `/workbench`, island live props and per-route bundles (r1.2 validated, owner decisions S34-Q1..Q5 = A 22-12-26) | cross-step (all) |
| `step-04-quant-mode-workspaces-spec.md` | Step 4 site-wide Quant Mode, site keymap and palette, transform dock (band-free monitoring subset, D-40), `/api/workspaces` (r1.2 validated, owner decisions S34-Q1..Q5 = A 22-12-26) | cross-step (all) |
| `step-05-backtest-engine-spec.md` | Step 5 backtest engine (+ MF-4) | `claude/quant-step5-backtest-spec` |
| `step-06-validation-cpcv-dsr-spec.md` | Step 6 validation, CPCV, DSR (+ MF-5) | `claude/quant-step6-validation-spec` |
| `step-07-ai-firewall-dsl-spec.md` | Step 7 AI firewall and DSL (+ MF-7a) | `claude/quant-step7-ai-firewall-spec` |
| `step-08-ai-discovery-dossiers-spec.md` | Step 8 AI discovery and dossiers (+ MF-7b) | `claude/quant-step8-ai-discovery-spec` |
| `step-08a-research-agent-spec.md` | Step 8A autonomous research agent on top of Steps 7-8 (D-46 approved, capped paid LLM spend) | cross-step (all) |
| `step-09-execution-core-allocator-spec.md` | Step 9 execution core and allocator (+ MF guard) | `claude/quant-step9-exec-core-spec` |
| `step-10-nautilus-hyperliquid-paper-spec.md` | Step 10 Nautilus / Hyperliquid paper trading | `claude/quant-step10-nautilus-hl-spec` |
| `step-11-live-rollout-tca-decay-spec.md` | Step 11 live rollout, TCA, decay | `claude/quant-step11-live-tca-decay-spec` |
| `step-12-portfolio-trade-tracking-spec.md` | Step 12 `/portfolio` trade tracker (D-47 approved; 12A/12B independent, 12C after Steps 9-11) | cross-step (all) |
| `step-V-direction-model-spec.md` | Step V, second version of the Direction Model (r3.1 final, approved 23-12-26 with D-52); seven phases beside rows 2, 5, 6 and 7, in two blocks | cross-step (all) |
| `step-Q-ui-craft-and-verification-spec.md` | Step Q UI craft and verification, between Step 11/12C and Step C (r3.1 final, approved 23-12-26 with D-51); its early part comes before Step 3 | cross-step (all) |
| `step-C-repository-cleanup-spec.md` | Step C repository cleanup, the last step (r3.2 final; D-50 approved 22-12-26). Its section (d) is the retirement ledger that every build PR adds to | cross-step (all) |
| `ops-linux-laptop-server-spec.md` | Ops: Linux laptop server (claims D-43); r2.2 adds section (j), the external heartbeat (D-45 approved 21-12-26), which supersedes the Windows heartbeat drafts under `process/general-plans/active/external-heartbeat_10-12-26/` | `claude/ops-linux-laptop-server-spec` |
