# Phase 09 - Owner-PC integrated run (S9 runbook, 10-12-26)

Input for step S9 of `phase-09-integrated-proof_PLAN_16-11-26.md` (section 12, Validate Contract V5). Live data is
read only. Probes are run by the owner, never by an agent, and always against a copy of the cache. Nothing here is
run in the live checkout (`C:\Users\jamir\Documents\my_site`); use a separate worktree on the merged `main`.

Record every output path, HTTP status and `generated_at` in the Phase 09 report.

## 0. Setup (owner, PowerShell)

```powershell
# worktree on the merged main (not the live checkout)
cd C:\Users\jamir\Documents\my_site-pair-trading
git fetch origin; git switch --detach origin/main

$live = "C:\Users\jamir\AppData\Local\my_site\data\cache"
$copy = "C:\Users\jamir\Documents\p09-copy\cache"
robocopy $live $copy /E /COPY:DAT /DCOPY:T
$env:SCREENER_CACHE_ROOT = $copy          # every probe below writes its report under the copy (PVL-09-5)
$API = "<live API base>"                  # e.g. http://127.0.0.1:8000
$WEB = "<live web base>"                  # the Tailscale address
```

Stop if `robocopy` exits 8 or higher.

## R1 - Sync state

```powershell
git -C C:\Users\jamir\Documents\my_site log -1 --format=%h
git rev-parse --short origin/main
Get-Content <sync-main log> -Tail 5
```

Expected: both hashes equal; the last `sync-main` line is not "skipped: not clean". Otherwise record and stop.

## R8 first - CoinGecko budget (Q5)

```powershell
curl.exe -s "$API/api/pair-trading/collection"
```

Read CoinGecko `month_used` (December). CoinGecko probes in R6 (`--cg0`, `--cg6`, `--source coingecko-treasury`)
run only if `month_used` + their calls <= 9,000 of 9,500. Otherwise record "deferred to the first days of next
month" and skip them.

## R2-R3 - Section and views (live API, read only)

```powershell
curl.exe -s "$API/api/pair-trading/section"
curl.exe -s "$API/api/pair-trading/universe"
curl.exe -s "$API/api/pair-trading/screen"
curl.exe -s "$API/api/pair-trading/pair?long=<L>&short=<S>"
curl.exe -s "$API/api/pair-trading/pair/activity?long=<L>&short=<S>"
curl.exe -s "$API/api/pair-trading/pair/context?long=<L>&short=<S>"
curl.exe -s "$API/api/pair-trading/timeline?long=<L>&short=<S>"
curl.exe -s "$API/api/pair-trading/evidence?long=<L>&short=<S>"
curl.exe -s "$API/api/pair-trading/headlines"
curl.exe -s "$API/api/pair-trading/conditions"
curl.exe -s "$API/api/pair-trading/conditions/market"
curl.exe -s "$API/api/pair-trading/supply/unlocks?coin=<L>"
curl.exe -s "$API/api/pair-trading/supply/coverage"
curl.exe -s "$API/api/pair-trading/supply/evidence?coin=<L>"
```

`<L>`/`<S>` = two real legs (for example ARB and AAVE). Record per call: HTTP 200, `generated_at`, and every source
with state `unavailable` or `stale` with its reason. An `unavailable` approved source without a named reason blocks
VERIFIED (Q3).

## R4 - Freshness rules F-1..F-8

```powershell
curl.exe -s "$API/api/system/status"
curl.exe -s "$API/api/freshness/summary"
curl.exe -s -o NUL -w "%{http_code}" -X POST -H "Content-Type: application/json" `
  -d '{\"dataset_id\": \"<a pair-trading dataset_id from /api/freshness/summary>\"}' "$API/api/freshness/retry"
```

Expected: every Pair Trading page present, `retry_allowed: false`, the retry returns 409.

## R5 - Universe parity (AC-2)

From the `/universe` response: `count` and `parity.match == true` against the narrative snapshot.

## R6 - Probes (owner only; real provider calls; `SCREENER_CACHE_ROOT` = `$copy`)

```powershell
uv run --project api python -m api.scripts.pair_trading_identity_probe --sleep 15
uv run --project api python -m api.scripts.pair_trading_probe_activity --cg0      # only if R8 allows
uv run --project api python -m api.scripts.pair_trading_probe_activity --cg6      # only if R8 allows
uv run --project api python -m api.scripts.pair_trading_probe_supply --source bybit-margin
uv run --project api python -m api.scripts.pair_trading_probe_supply --source coingecko-treasury   # only if R8 allows
# The headlines probe treats any inherited SCREENER_CACHE_ROOT as live and refuses it; clear it for this one
# command (the probe sets it to --cache-root itself), then restore it.
$prev = $env:SCREENER_CACHE_ROOT
$env:SCREENER_CACHE_ROOT = $null
uv run --project api python -m api.scripts.pair_trading_probe_headlines --cache-root $copy --phase 05b
$env:SCREENER_CACHE_ROOT = $prev
uv run --project api pytest api/tests/pair_trading -m integration -q
```

Record each report path (under `$copy`), exit code, request count. Stop a probe at the first rate-limit response.
Never call a `pending` or `rejected` source. AC-3, AC-8, AC-16 live legs.

## R7 - Unlock schedules (AC-14)

```powershell
uv run --project api python -m api.scripts.pair_trading_unlock_review check
Get-ChildItem "$live\pair_trading\supply" -Directory | Sort-Object Name | Select-Object -Last 3   # list only
```

Record effective entries, coins with "no unlock schedule in the source" by name, newest archive day and missed days.

## AC-11 - Real headline sample (S6 tooling)

```powershell
New-Item -ItemType Directory -Force C:\Users\jamir\Documents\p09-ac11 | Out-Null
Copy-Item "$live\pair_trading\headlines\items-2026-12.json" C:\Users\jamir\Documents\p09-ac11\items-2026-12.json
uv run --project api python -m api.scripts.pair_trading_headline_sample draw `
  --copy C:\Users\jamir\Documents\p09-ac11\items-2026-12.json --seed 20261210 --n 500 --on 2026-12-10 `
  --out-sample C:\Users\jamir\Documents\p09-ac11\real\real_sample_2026-12.json
```

The script refuses any path under the live cache root. It writes the sample (labels empty) and the owner table
`phase-09-ac11-owner-table_10-12-26.md` (50 rows). Owner: fill the last column of every row with coin ids or
symbols, comma separated, or `-` when the title is about no universe coin. The agent labels every item from the
title alone, without the tags (a JSON object index -> coin ids), then:

```powershell
uv run --project api python -m api.scripts.pair_trading_headline_sample merge `
  --sample C:\Users\jamir\Documents\p09-ac11\real\real_sample_2026-12.json --agent-labels <agent labels json>
uv run --project api python -m api.scripts.pair_trading_headline_accuracy --sample-dir C:\Users\jamir\Documents\p09-ac11\real
```

Pass condition: `wrong_on_ordinary_word_coins == []`. Record shares, size, date, rules hash, owner-vs-agent agreement,
added ordinary-word strata and the stored-vs-retagged differences. Commit the labelled sample under
`api/tests/pair_trading/fixtures/headlines/accuracy/` only after labels are filled (the committed-sample test
measures every file in that folder).

## R9 - Owner walk (User Confirmation)

Open `$WEB/pair-trading`, `$WEB/pair-trading/pair`, `$WEB/pair-trading/timeline` and `$WEB/pairs` over Tailscale with
two legs chosen. Record "it works" or the defects seen.

## After the run

Remove the copy when the report is written: `Remove-Item -Recurse C:\Users\jamir\Documents\p09-copy`.
