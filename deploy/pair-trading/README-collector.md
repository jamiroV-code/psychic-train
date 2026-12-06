# Pair Trading collector

The Pair Trading section's bar collector runs as its own process (owner decision D-PT-2, option B), separate from
the API. It collects price bars (1m, 15m, 1h, 1d) for every eligible coin with a verified market on an approved
source (Binance spot, Bybit spot) and the US-dollar conversion bars (`usdt-usd`, `usdc-usd` from Kraken), inside the
owner-approved share of each exchange's request limit (`api/data/pair_trading/budget_shares.json`).

## Start and stop

- By hand: `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\start-pair-collector.ps1`.
  Stop with CTRL+C or by closing the window. `-DryRun` prints what would run and starts nothing.
- At logon: the owner registers the task once with
  `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\pair-trading\register-collector-task.ps1`
  (`-DryRun` to preview, `-Remove` to delete it). The task `mysite-pair-collector` runs as you, without elevation,
  restarts up to three times a minute apart and has no time limit.
- Code root and cache root (go-live B-h): both scripts take optional `-RepoRoot <code checkout>` and
  `-CacheRoot <cache root>`, in the same order as `deploy\run-perp-collector.ps1`: the parameter, else `RepoRoot` /
  `CacheRoot` (or `<DataRoot>\cache` when `DataRoot` is set) in `%LOCALAPPDATA%\my_site\deploy.psd1`, else (cache only)
  an inherited `SCREENER_CACHE_ROOT` (or `SCREENER_DATA_ROOT\cache`), else `api\data\cache` under the config's `RepoRoot`.
  Registered with `-RepoRoot`, the task runs that checkout's own launcher in that folder and passes both values on.
  Use the canonical single checkout the live API runs and `<DataRoot>\cache` (the cache root the live API reads); check with `-DryRun` first.
- Exit codes: 0 stopped cleanly, 2 `PAIR_TRADING_COLLECTOR` is not exactly `1`, 3 another collector already runs on
  this cache root, 4 it could not start. The launcher logs them under `%LOCALAPPDATA%\my_site\logs\pair-collector.log`.
- The collector reads its job list (`api/data/pair_trading/collector_jobs.py`) once, when it starts. After a pull
  that adds or changes job lines (later phases add their own lines there), restart it: stop the task or process
  and start it again, otherwise the new jobs do not run.

## Where its state lives

Everything is under the cache root the API uses (`CacheRoot` in `%LOCALAPPDATA%\my_site\deploy.psd1`, else
`api\data\cache` in the repo):

- `pair_trading\_collector\heartbeat.json`: process id, last tick, last sweep per interval, last error;
  `collector.lock`: the single-instance lock (pid and process creation time, so a reused pid does not hold it);
  `job_runs.json`: last runs of the daily and weekly jobs (prune, identity probe), so a restart does not rerun them.
- `pair_trading\_budget\<host>.json`: the venue budget ledger shared by every program caller that imports it.
- `pair_trading\bars\...`: the bars, one folder per coin, source, market and interval. Each folder keeps
  `_summary.json` (per day, month or year file: first and newest bar, row count, gaps), which `/collection` reads
  instead of the bar files. The collector brings every summary up to date when it starts (about 15 s for the H3
  store); until then the first `/collection` call on a store without summaries reads every bar file once (about
  35 s there) and saves them. `.write.lock` in a folder is held while one partition is merged (a stale one is taken
  over). `btc-reference` has no folder of its own: it reads `bitcoin\binance-spot\BTCUSDT`.

The status panel on `/pair-trading` reads the collector state from the heartbeat: `running`, `not-running` (with
the last tick) or `not-started`.

## One collector per PC

The lock and the ledger are per cache root. A collector started from another checkout or with another cache root
does not see this one and would spend the same exchange limits a second time. Run exactly one, from the deployed
checkout.

## What a gap after downtime looks like

When the collector was off, the next sweep fetches the missed bars again from the same exchange, as long as the
exchange still serves them (Binance and Bybit page back far; Kraken serves only its newest 720 bars per interval).
A span the exchange no longer serves stays a gap with its real start and end. A bar is never copied from another
exchange, and a minute without trades on the conversion market reads "conversion unavailable".
