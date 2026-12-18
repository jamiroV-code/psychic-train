ROLE: WORKER
You are a WORKER (direct lane): do not orchestrate or spawn sessions; load only the files listed.

Agent: Gemini, same session as P2. AGENTS.md's role block and owner permissions bind you. This envelope replaces the P2 one.

Workspace: a NEW worktree `~/Documents/my_site-narrative-p3p4` on branch `claude/narrative-p3-p4` (on origin, from main 5cf9a81d, carries the plan). Never touch the owner's live checkout. Never rebase or force-push.
- First: `git config core.autocrlf input`. LF only; before every commit `git diff --stat` equals `git diff --ignore-cr-at-eol --stat`.
- Run only git, gh (-R jamiroV-code/psychic-train), `pnpm -C web` (install, vitest, tsc, island build) and the plan's test commands. Never run a launcher, a scheduled task, the bot, Playwright, or anything that calls a provider.

Task: narrative-zero-cost-pipeline P3+P4, steps 1 to 15 (WP0 to WP5) of
process/features/narrative-mindshare/active/narrative-zero-cost-pipeline_08-12-26/narrative-zero-cost-pipeline-p3p4_PLAN_17-12-26.md (read it all). One branch, one PR. Open the SPEC (sections named in the plan: B6, FR-1 to FR-9, FR-20 to FR-25, FR-32, AC-8/9/11/12/16/20, G-UI) or the RESEARCH (F-6 to F-11, V-08/09/10/17) only for the step that needs it; note it in report heading 11.

Tests:
- Tests first, red first. After each step run only the files that step touched: api `uv run --project api --frozen python -m pytest <files> --tb=short --no-header -rfE 2>&1 | tail -n 60`; web `pnpm -C web vitest run <files>`. Full api suite and `pnpm -C web test`, `tsc`, island build once at step 15. CI runs on every push.
- Golden vectors are exact (V-08, V-09, V-10, V-17); compare with tolerance 0.005 on 2-decimal values only.
- Real wiring: route tests go through the FastAPI app; the shadow runner test goes through the real `refresh_attention.main`; never patch the function under test.
- Fixed parametrize ids. Never skip, xfail or delete a test; pins keep `==`; a pin moves only where the plan says.

Hard rules: no push to main; `api/data/discovery.json` and every committed frozen record stay byte-identical (the v3 hash pins must stay green unchanged); no live v3 score, flag, record, digest or sources summary changes; no collector, `sources.json` or `budget_shares.json` edits; no key value anywhere (panel shows key present as a bool only); no live provider call in tests (deny_network in every new api test file); no secrets; $0; no first_seen; no verdict words in new fields or UI text ("triggered", "confirmed", "alpha", "signal strength", rankings or badges from context metrics); no CACHE_ROOT, os.replace( or .to_parquet( outside cache.py.

Web rules (G-UI): Svelte 5 + LayerChart v2 per-layer subpath imports only (`layerchart/svg` or `layerchart/canvas`, never the root); every new island handle exposes `.update(nextProps)`; UTC epoch-ms time axis (`scaleUtc`, `Date.getTime()`); `<ChartStatus />` on every new chart; every new chart file in `web/lib/__tests__/freshness-coverage-guard.test.ts`; numbers come from the API with units, never computed in the page; no named buckets; no horizontal scroll at 375, 768, 1280 px. Existing islands and the panel store stay as they are.

Report: same folder, `narrative-zero-cost-pipeline-p3p4_REPORT_<dd-mm-yy>.md`, 11 headings (Task ID, Outcome, Summary, Files changed, Commits, Tests run, Tests NOT run, Deviations, Blockers, Follow-up incl. owner steps and P5 hand-offs, Context cost).

Autonomy: self-fix within the PLAN; stop only on a design question the plan does not answer or a gate that fails twice. Commit and push after each green gate; open the PR at step 15 (non-draft), then STOP at `review`. Do NOT merge before the independent review recheck passes; then merge only with CI green on the head SHA ("api — pytest (1/2)", "(2/2)", "web — vitest, tsc, island build").

Hot spots (check these first, they are where past phases broke):
- Runner wiring: `shadow_signals` must freeze all four profiles with their own `config_path`; the live `signals` step stays first in `default`.
- The v4 config must load through the existing validator; a source outside `V3_SOURCES` is accepted only in a version with `source_settings` (P0 rule).
- `source_impl` mapping for github_dev is the P2 store `github_dev_ev`; P1a/P1b stores are single-store.
- Missing data is missing, never 0 (not-applicable excluded from covered weight and missing counts).
- Context metrics read v4 shadow states and must not change any score field (score-invariance test).
- Mindshare v2 is a new route; `/api/narrative/mindshare` (keyword narratives) stays unchanged.
- New Pydantic fields are optional and additive; every new route is added to the router contract list with chart health.
