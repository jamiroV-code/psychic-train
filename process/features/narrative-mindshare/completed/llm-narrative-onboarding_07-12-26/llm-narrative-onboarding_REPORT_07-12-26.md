# LLM narrative onboarding — closeout REPORT (07-12-26)

**State:** ready to archive (shipped and running live); open risks below are follow-ups, not blockers.

## Shipped
| PR | Change |
|---|---|
| #255 | LLM narrative onboarding: Cloudflare Workers AI drafts coin placements, narrative definitions and history keywords; deterministic validation V1–V15; owner approves in Telegram via single-instance narrative bot; PC attention refresh task |
| #256 | `route_source` test flake fix |
| #257 | Narrative bot key handling StrictMode fix; feature switch set to `live` |
| #258 | Live-checkout safeguards (no edits/builds in the live checkout; sync-main build/swap/rollback) |
| #259 | All data collection moved off GitHub Actions onto the owner PC; only `ci.yml` remains |
| #261 | D-35 docs (open at time of writing) |

## Owner decisions
- Provider: Cloudflare Workers AI free plan. Main `@cf/qwen/qwen3.8-27b`, default reasoning, `max_tokens` 10000; fallback `@cf/openai/gpt-oss-120b`.
- OpenRouter/Nemotron dropped (NVIDIA trial terms).
- Neuron cap 9000/day with a 14-call reserve.
- Mode `live` permanently until the owner disables it.
- Reddit/X stay off behind the `mysite_collector` switch.
- No GitHub data jobs.

## Probe evidence
See `llm-narrative-onboarding_probe-report_07-12-26.md`: PR-1/PR-5 strict json_schema PASS for both models; PR-3 Telegram 409 semantics (newer poller wins → heartbeat lock is the guard); PR-4 keyless CoinGecko/Wikipedia refresh PASS from the PC; PR-6 model search PASS; PR-7 `cf-ai-neurons` header used for budget; PR-8 `max_tokens` 2000 FAIL (length) → 10000.

## Open risks / follow-ups
- Narrative bot live since 2026-12-07 18:49 (scheduled task `mysite-narrative-bot`); monitor first approvals and neuron use.
- `mysite-attention-refresh` daily 07:40; first scheduled run not yet observed here.
- Hyperliquid exits 2 until it has 90 days of history (expected).
- Flaky browser test `test_browser_cdp` (real pipe).
- Unpushed local branch `claude/live-comparison-20261206` (2 commits) in `C:/Users/jamir/.omp/wt/comparison-live-20261128`: owner to check.
- First real run of sync-main build/swap/rollback not yet observed.
