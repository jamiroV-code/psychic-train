# Handover: narrative design thread (14-12-26, 13:00 Brussels)

> **Update 14-12-26 16:05 Brussels:** open work item 1 is done. The slice B recheck patch was pushed to all 11 quant spec branches at 14:11 Brussels (commit "docs(specs): slice B recheck against merged 1c6bb9fd"); do not apply it again. Quant handover: `process/research/specs/quant-upgrade-handover_14-12-26.md` on any `claude/quant-step*` branch.

You are taking over the design/spec thread for the my_site narrative work (repo `jamiroV-code/psychic-train`, public). Read the repo's CLAUDE.md first. This thread writes specs, plans, validate contracts and WORKER envelopes, and runs independent reviews. A Gemini agent builds from the envelopes that the owner (j) pastes into it. It does not write production code.

## Where things stand

- **Slice A** (narrative onboarding follow-up): merged, PR #289.
- **Slice B**: merged, PR #294, merge SHA 1c6bb9fd, CI green. My independent review was `pr294-independent-review_14-12-26.md` (this folder). All 10 fixes were applied.
- **Program P0 (Foundation), zero-cost narrative pipeline:** ready to build.
  - INNOVATE-P0 is approved with j's 6 pins.
  - PLAN r4 is accepted: 94 steps plus 32a, WP0 to WP10. The strict validator reports 0 fail and 0 warn. The gate is CONDITIONAL, which j accepted at 14-12 12:54 UTC, so EXECUTE is legal.
  - The Gemini envelope `narrative-zero-cost-pipeline-p0_REF_14-12-26.md` (6,593 B) has been given to j.
  - Repo location: branch `claude/narrative-p0-foundation` (last commit 716d9e81), folder `process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/`. Copies are in this project-files folder.
- **P-10 probe** (read-only, run on j's PC): outcome B2. Of 119 coins, 26 have an ohlcv 1d cache, 63 including pair bars, and 56 have neither (about 34 of those are stables or funds). Decision: full close chain, with `FETCH_ENABLED=True`.

## Open work, in order

1. **Push the quant spec slice-B recheck (not yet pushed).** The edits are saved as `quant-specs-sliceB-recheck_14-12-26.patch` (this folder). The patch is against tree f2dd1bcb of `process/research/specs/`, base commit 35f0cc19 on `claude/quant-step1-specs`. j said to do this when they say "push specs".
   - Mirror branches, all with the identical specs tree: `claude/quant-step1-specs`, `-step2-catalog-spec`, `-step5-backtest-spec`, `-step6-validation-spec`, `-step7-ai-firewall-spec`, `-step8-ai-discovery-spec`, `-step9-exec-core-spec`, `-step10-nautilus-hl-spec`, `-step11-live-tca-decay-spec`, plus `claude/ops-linux-laptop-server-spec` and `claude/momentum-factor-spec`.
   - For each branch: check that `git rev-parse origin/<b>:process/research/specs` is still f2dd1bcb, then `git apply` the patch, commit and push. If another thread changed the tree, merge by hand and never overwrite their edits.
   - Then copy the updated files to `/mnt/project-files/quant-platform-step*/`. Those copies are older than the branches.
   - What the patch does: 8 `[SLICE-B SYNC]` tags become `[SYNCED 14-12-26 (slice B, 1c6bb9fd)]`. It also covers several fixes:
     - S1-19: the overlay also appends market rows.
     - S5-06/S9-03/S1-05: Hyperliquid mapping is gated only by source approval, so Steps 5 and 9 must gate on it.
     - `USD_QUOTES` lives in `venue_lists.py:31`, including BUSD and TUSD.
     - Line-number shifts.
2. **Independent review of the P0 PR** when the Gemini worker reports it ready for review. Use two reviewers, as for slice B: bot side, and Pair Trading/venue side. Check the diff against PLAN-P0 r4 and the envelope's owned-file list, and look for new skips or removed tests. Write the findings to a file in this folder and give j the path for the worker.
3. **Recheck class-2 quant tags** (S1-01, S1-10, S2-01, S2-04, S5-01, S5-03, S9-01, S9-02) when the Pair Trading finalization lands.
4. **Later program phases P1 to P5:** INNOVATE, PLAN, the two-validator PVL loop, then the envelope. SPEC: `narrative-zero-cost-pipeline_SPEC_08-12-26.md` (this folder).
5. **Owner steps j still owes for slice B:** restart `mysite-narrative-bot` once after sync-main, then run the live checks OH-03, OH-04 and OH-05.

## Standing rules from j

- "Whenever changes are made which are crucial for the big quants upgrade, the specs are updated and the stepplan as well." No separate step-plan file exists. The step order lives in the specs and in `governance-d39-d42-draft.md`. Other threads (momentum, Pair Trading, ops) edit the same spec files, so re-read before every write.
- Quant naming: use `collected_at`, `backfilled` and `method`, never `first_seen`.
- Keep token usage low: short replies, few subagents.
- $0 budget: no paid APIs. No live provider calls from tests. No secrets anywhere; never log `PAIR_TRADING_COINGECKO_DEMO_KEY`.
- Never push to main, never force-push. Merges go through a PR only when all merge gates are evidenced. A change to CLAUDE.md or AGENTS.md needs j's diff check.
- Never touch j's live checkout `C:\Users\jamir\Documents\my_site`: no edits, pulls, syncs, builds or restarts there. Read-only probes go through Remote Control running from TEMP (`uv run --no-project --with ...`).

## Conventions

- Plan check: `node .claude/skills/vc-generate-plan/scripts/validate-plan-artifact.mjs --strict <plan>`.
- PVL: two validators in a loop until the findings settle. Log each cycle in the task folder's `results-*.tsv`. Gate rule: `Gate: PASS`, 3 or more lines in `results.tsv`, or user acceptance of a CONDITIONAL verdict.
- Envelope: the first line is `ROLE: WORKER`. It must be at most 8,000 B and name its plan, owned files, gates and the 11-heading report. Use slice B's and P0's REF files as templates.
- Docs commits go on `claude/...` branches. Copy key docs into this project-files folder too.
