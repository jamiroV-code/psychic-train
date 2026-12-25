---
name: context:all-tests
description: "Test runners, commands, verification order, debugging reference, and known gaps"
keywords: pytest, vitest, playwright, test, e2e, runner, coverage, fixture, debugging, isolated_cache, gate, flake, seeder, container
date: 24-12-26
---

# my_site - All Tests

How to run, write and debug tests here. **Which tests a change needs** (tiers RT0 to RT4), the test budget, the retry limit and the no-re-run rule are in operating-instructions.md, their only home. Past runs, counts and per-phase test inventories: `process/archive/all-tests-archived_24-12-26.md` (history, not needed for a task).

## Commands

| What | Command, from the repo root unless it says `cd web` |
|---|---|
| Install | `uv sync --project api --frozen --group xreader`; `cd web && pnpm install --frozen-lockfile` (never `pnpm install` at the root) |
| One backend file | `uv run --project api pytest <file> -q -n 0 --tb=short --no-header` |
| Full backend | `uv run --project api pytest api/ -q --tb=short --no-header -rfE 2>&1 \| tail -n 60` |
| Real network, opt-in | `uv run --project api pytest api/ -m integration`; only the owner runs it |
| Web unit | `pnpm --filter web test`; one file: `pnpm --filter web test -- <file>` |
| Types | `pnpm --filter web exec tsc --noEmit --incremental false` |
| Chart islands | `cd web && pnpm build:islands` |
| Browser (E2E) | `cd web && COMPARISON_E2E=1 SCREENER_REFRESH_WORKER=0 pnpm test:e2e --trace off <name>` |

Set `UV_FROZEN=1` so `uv run` never rewrites `uv.lock`. Module paths (`api.main:app`) resolve from the root, but `pyproject.toml` lives in `api/`, hence `--project api`.

To find tests, do not look for a list here: `grep -rl <module> api/tests web --include='*test*' --exclude-dir=node_modules`, `pytest --collect-only -q <dir>`, or `playwright test --list`.

**CI** (`ci.yml`) runs pytest in two halves, vitest, `tsc` and the island build. It does not run Playwright or the `integration` tests. Step Q of the big upgrade brings browser tests into CI; until then the person or agent that changes a page runs them.

**Order:** the narrowest existing test, then unit and integration, then browser tests when a page or flow changed, then the full suite once.

## Where tests live

| Folder | Covers |
|---|---|
| `api/tests/data/`, `analytics/`, `routers/`, `scripts/` | Same split as the code. Attention pipeline: `data/attention/`, `analytics/attention/` |
| `api/tests/pair_trading/`, `perp/`, `portfolio/`, `cycle/` | One feature each |
| `api/tests/deploy/` | Shape of the PowerShell launchers and systemd units |
| `api/tests/tooling_guards/` | Rules of the repository: storage and database openers, provider hosts, verdict words, no data jobs on GitHub, git flow |
| `web/**/__tests__/` | vitest; `freshness-coverage-guard.test.ts` checks every page and chart |
| `web/e2e/` | Playwright; `route-inventory.ts` lists every page, and CI fails when one is missing |

A new page, router, chart, dataset, collector or store must pass the guards named in architecture.md, "Platform Integration Contract".

## Fixtures and isolation

- `isolated_cache` (opt-in) points `CACHE_ROOT` and `SCREENER_DATA_ROOT` at a temporary folder. **Every test that can reach a cache path must use it**; one that forgets it writes over real files and passes. In a module where any test can, use an autouse fixture that depends on it and also redirects `watchlist_store.DEFAULT_WATCHLIST_PATH`. Verify with `--setup-show`, not with a grep.
- Never call `monkeypatch.undo()` together with `isolated_cache`: it undoes the redirect as well. Use `with pytest.MonkeyPatch.context() as mp:`.
- Tests make no live provider or Telegram call: `_no_live_requests` (`api/tests/conftest.py`) refuses it and fails the test. Attention tests also call `deny_network(`, use `httpx.MockTransport` and a fake clock (`api/tests/p1b_support.py`), and fake keys.
- `api/tests/perp/conftest.py` isolates the cache and the Perp root for that folder by itself.
- Perp, direction and confirmation records of the owner are never read, written or seeded by a test.

## Browser tests

- `playwright.config.ts` starts the API and the web itself on loopback, on a seeded cache. It never reuses a running server.
- Pick exactly one fixture mode. `COMPARISON_E2E=1` is the normal one; `pnpm test:e2e` runs `daily-data-gap.spec.ts` apart with `D18_E2E=1`.
- The default list is `testMatch` in that file. `narrative`, `perp`, `pairs`, `regime` and `collector-status` are not in it: run one with a temporary config that has, for example, `testMatch: ["narrative.spec.ts"]`.
- Another port or root: set `E2E_CACHE_ROOT`, `E2E_API_PORT`, `E2E_WEB_PORT` and `NEXT_PUBLIC_API_BASE_URL` together. The root must be a new disposable folder outside every checkout; the seeder refuses folders it did not mark. Details: `api/scripts/BOOTSTRAP.md`.
- `playwright.live.config.ts` checks the live site and runs only on the owner's PC.
- Check a page by eye at 1440, 1024 and 375 px for overlapping text: a test that an element exists does not see that.

**Cloud container:** set `PLAYWRIGHT_CHROMIUM_PATH` to the installed Chromium. The full api suite takes about 29 minutes. Providers are blocked. Two failures come from the container and not from the code: `test_supply_archive::test_members_are_read_only...` (runs as root) and `test_fixture_seams::test_fake_x_cookie_recorder_reports_duplicate_ct0` (proxy).

## Green does not mean verified

Suites here have often passed against something other than the real thing. The rules that came out of it:

1. **Pin the real contract, not the mock's.** Library names, return shapes and symbols were wrong behind green mocks (`pandas_ta_classic`, `BTC/USDC:USDC`). Template: `test_board_integration.py::test_board_against_real_exchange`.
2. **A default argument is bound at import.** Patching the module constant afterwards does nothing. Resolve it inside the function.
3. **A test that touches a real user file is a data-loss bug.** One once deleted a coin from the live watchlist.
4. **"Does it crash?" is not "is it right?"** A function whose numbers a person reads needs at least one golden value worked out by hand.
5. **Test across the boundary the data crosses.** Write to Parquet and read back through DuckDB; that is where the time zone changed. Template: `test_cache_timezone.py`.
6. **When two checks disagree, believe the one that states the outside contract** (an exchange week opens Monday 00:00 UTC).
7. **A fixture writer uses the reader's own writer function,** or is checked against the reader's format. `seed_e2e_cache.py::seed_pairs` checks that every designed state is really there.
8. **A boundary without a test is a finding.** All backend and web suites were green while every board request answered 500.
9. **Include a mixed case.** One row with a reason and one without turned `None` into `NaN` and broke `/history` on the second day.
10. **Break the guard on purpose once** and see the test go red. Do the same with a grep gate, in both directions: `to_parquet(` also matches `_atomic_to_parquet(`.
11. **Wait for the thing you assert,** also for a mock (`await waitFor(...)`); an element that is already there proves nothing about an effect that still runs.
12. **An author's own PASS is not an independent one.** Independent checks found real faults each time.

A flaky test is fixed at its cause, never just run again.

## Debugging

| Symptom | Likely cause |
|---|---|
| `uv` cannot find the project | `--project api` is missing |
| `ReferenceError: React is not defined` in vitest | `@vitejs/plugin-react` missing in `vitest.config.ts` |
| 200 with `available: false` everywhere | Read `reason`: `bad-symbol` is a config error, `source-unavailable` is the provider. On the page: the `data-reason` attribute |
| Browser shows `Failed to fetch` and no status | The API answered 500 without CORS headers. Ask the endpoint directly, or use Playwright's `request` fixture |
| Every E2E board request fails | The content of `SCREENER_WATCHLIST_PATH`: it must be `{"coins": [...]}` |
| Only the first request after a start is slow or fails | Cold start: `load_markets()` takes about 12 s, then coins load one by one |
| Cached times in a local zone, or daily bars at 01:00 | A DuckDB read that bypasses `cache._connect()` |
| Weekly bar late or in the future | `uv run --project api python api/scripts/check_weekly_anchor.py` (reads only) |
| A series looks right locally and wrong in UTC | Compare weekdays with `pd.to_datetime(..., utc=True)` |
| `ZoneInfoNotFoundError` for an alias in CI | `tzdata` must be a runtime dependency of the API |
| `_real_data_snapshot` guard fails | A live collector writes to the repo's cache during the run |
| Context tiles never load in `next dev` | StrictMode mounts twice; the hook must forget aborted requests |
| Windows: `bash` missing, or a worktree's path too long | Known on the PC. For the path: empty the folder with `robocopy <empty> <target> /MIR` first |

## Known gaps

- Golden values exist for cointegration, weekly bars, scoring and calibration. Most regime and indicator output has none.
- Only the OHLCV readers have a test for the UTC contract; liquidity, LiqTide, narrative and legs do not.
- Provider adapters other than ccxt have tests for failures, not for the real answer.
- Hyperliquid's opt-in test was never run against the exchange from here.
- The "SANDBOX NOTE, written but never executed" headers in `web/components/screener/__tests__/` are out of date.
- Browser tests do not run in CI (see above).

## Keep this file short

At most 15 KB (Step C sets that as a guard). A command, a trap or a gap belongs here. Results of a run go in the task's report, and a list of tests goes nowhere: the commands above give it.
