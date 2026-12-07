# LLM narrative onboarding: Phase 0 probe report (07-12-26)

Probe script (owner-run, not committed): `%TEMP%\llm-onboarding-probes.ps1`. No secrets recorded here.

| ID | Result | Evidence (owner run, relayed by Main) | Consequence |
|---|---|---|---|
| PR-1 | PASS (earlier) | gpt-oss-120b strict json_schema | fallback model |
| PR-2 | OBSOLETE | OpenRouter removed | — |
| PR-3 | NOT RUN YET | — | lock-only single instance if it fails |
| PR-4 | NOT RUN YET (started, cancelled at pause) | — | — |
| PR-5 | PASS (earlier) | qwen3.8-27b strict json_schema | main model |
| PR-6 | **PASS** | `GET /accounts/{id}/ai/models/search?search=<name>` returns exact-name hits for `@cf/qwen/qwen3.8-27b` and `@cf/openai/gpt-oss-120b`; item keys `[id, source, name, description, task, created_at, tags, properties]` | `check_available` matches on `result[].name` (as coded) |
| PR-7 | **PARTLY ANSWERED** | Every response carries header `cf-ai-neurons` (e.g. `625.26`). Over-limit shape from Cloudflare docs/community: HTTP 429, `errors[].code` 4006 | Budget guard settles on the real `cf-ai-neurons` header; rate estimate only when the header is missing. 4006 = over-limit (setting) |
| PR-8 | **FAIL** | max_tokens 2000 → `finish_reason=length`, empty content, 2000 out tokens, 625 neurons, 49 s | 2000 is too small for qwen reasoning |
| PR-9 | **INFO** | Default effort, max_tokens 8000 → `stop`, 983 in / 4255 out, 1278 neurons, 88 s, valid JSON, primary `real-world-assets`, secondaries `[real-world-assets, defi, layer-1]` (primary duplicated). `reasoning_effort=low` → `stop`, 551 out, 200 neurons, 11 s, valid JSON, but missed `layer-1` | Owner keeps default (highest) reasoning |

## Owner decisions (07-12-26, relayed by Main)

- Qwen at default reasoning effort, `max_tokens` 10000, request timeout 240 s.
- `finish_reason=length` or empty content = provider failure → fallback to gpt-oss-120b.
- `daily_neuron_cap` stays 7000. Worst case ~1300–1600 neurons per coin call → 3 coins/day fits with ~1 retry. The daily pass checks remaining neurons before every call.
- Validation: a primary repeated among the secondaries is removed (dedupe) and recorded as a normalization, not a rejection. Evidence quotes match verbatim modulo trailing punctuation/whitespace.

## Still to implement on resume (code)

- `llm_client`: treat `finish_reason == "length"` as a provider failure; settle neurons from the `cf-ai-neurons` response header (fallback: usage × rates, then the pre-send bound).
- `llm_onboarding_validate`: dedupe primary-in-secondary with a `normalized: primary removed from secondaries` flag; quote matching ignores trailing punctuation/whitespace.
- Neuron guard (planner decision 07-12-26, supersedes the 7000 cap and the max_tokens worst-case bound): `daily_neuron_cap` 9000 (free plan cannot bill above 10,000; it only errors 429/4006). Before each call, reserve = max of the real `cf-ai-neurons` costs of the last 14 calls for that model (1,600 when there is no history); refuse when spent_today + reserve > cap. A 429/4006 still means over-limit: stop for the day and alert. Store a per-model rolling list of the last 14 header costs in `state/budget.json`.
