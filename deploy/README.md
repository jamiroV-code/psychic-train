# my_site on your own PC, over Tailscale only

**TL;DR** — The API and web app run on your Windows PC and listen only on its Tailscale
address (`100.x.y.z`). Your phone reaches them through the Tailscale app. Nothing listens on
your home network or the internet, nothing is paid for, and nothing public is created. The PC
does not have to be always on: after downtime, the API start pulls the latest code
automatically; recomputing caches stays a manual step for now.

Full plan (with the long version of every step): `process/general-plans/active/deployability_28-09-26/deployability_PLAN_29-09-26.md`.

```
+---------------------------------------------------------------------------------+
| HARD STOP — NEVER DO ANY OF THESE                                               |
|                                                                                 |
| - Do NOT use Tailscale Funnel (`tailscale funnel` / `serve --funnel`): it makes |
|   the app public on the internet. Never.                                        |
| - Do NOT add port forwarding on your router, dynamic DNS, a subnet router or an |
|   exit node for this app.                                                       |
| - Do NOT bind the API or web app to 0.0.0.0 (all interfaces).                   |
| - Do NOT move this to a cloud host or anything paid.                            |
|                                                                                 |
| If a step ever seems to need one of these, stop and ask first.                  |
+---------------------------------------------------------------------------------+
```

## What this is

| Piece | What it does |
|---|---|
| `config.example.psd1` | Example settings. Copy it to `%LOCALAPPDATA%\my_site\deploy.psd1` and edit the paths. Holds nothing private. |
| `_common.ps1` | Shared helpers: load the config, wait (bounded) for the Tailscale address, log to `%LOCALAPPDATA%\my_site\logs\`, stage A pull. |
| `start-api.ps1` | Waits for the Tailscale address, runs the stage A pull, sets `SCREENER_CORS_ORIGINS`, starts the API on `<tailscale-ip>:8000`. `-DryRun` prints what it would do. |
| `start-web.ps1` | Starts the built web app (`next start`, never the dev server) on `<tailscale-ip>:3000`. `-DryRun` available. Refuses a stale build, frees only the web port, smoke-checks the new server (see "Restarting safely"). |
| `build-web.ps1` | Builds the web app with `NEXT_PUBLIC_API_BASE_URL=http://<tailscale-ip>:8000` baked in. `-DryRun` available. Frees only the web port first, then writes the build marker after a successful build (see "Restarting safely"). |
| `register-tasks.ps1` | Creates Task Scheduler tasks `mysite-api` and `mysite-web` that start at your logon (no admin, no SYSTEM account). `-Remove` deletes them. |
| `start-collector.ps1` | Starts the attention collector (X and Reddit) as its own process, so API restarts never interrupt it. `-DryRun` available. Not registered by `register-tasks.ps1` (see "Collector (separate from the API)"). |

**These scripts were written in a container that has no PowerShell.** Most automated deploy
tests check script text; `run-perp-collector.ps1` has a Windows PowerShell `-DryRun` behavior
test. Run the parse check (B5) and dry runs (B6) before anything else.

## Current Perp publication (22-11-26)

The user subsequently authorized actual-site publication. The existing private URL now includes **`http://100.112.66.11:3000/perp`**, built from **`C:\Users\jamir\Documents\my_site-perp-stance-s1`**, not canonical `my_site`. Only the actions of `mysite-api` and `mysite-web` were retargeted to `%LOCALAPPDATA%\my_site\perp-site\start-api.ps1` / `start-web.ps1`; logon/retry settings and principals are unchanged. These durable launchers keep the Tailscale-only bind and normal startup/smoke guards.

Shared `deploy.psd1` remains unchanged, pointing at canonical `my_site`, so independent collectors are not retargeted. The API explicitly retains canonical market cache, watchlist/layout, equities, narratives and private confirmation-history paths. No data was moved or seeded. The model module list is empty. Candidate auto-pull remains disabled; the source stays pinned to this task branch, with local commits now explicitly authorized by the owner. A local commit is not a push/merge or source migration. Do not use the generic canonical-root build command below and assume it rebuilt this published candidate.

**Rebuild the currently published source** after a web change (normal PowerShell; do not start another web copy):

```powershell
$source = 'C:\Users\jamir\Documents\my_site-perp-stance-s1'
. "$source\deploy\_common.ps1"
$config = Import-MySiteConfig -LogName 'build-web'
$config.RepoRoot = $source
Stop-ScheduledTask -TaskName mysite-web
Stop-WebPortListener -Config $config
Set-Location "$source\web"
$env:NEXT_PUBLIC_API_BASE_URL = 'http://100.112.66.11:8000'
$env:NEXT_TELEMETRY_DISABLED = '1'
& 'C:\Program Files\nodejs\node.exe' node_modules/vite/bin/vite.js build --config vite.islands.config.mjs
if ($LASTEXITCODE -ne 0) { throw 'Island build failed; do not start a stale build.' }
& 'C:\Program Files\nodejs\node.exe' node_modules/next/dist/bin/next build
if ($LASTEXITCODE -ne 0) { throw 'Production build failed; restore the prior deployment before serving.' }
Write-WebBuildMarker -Config $config
Start-ScheduledTask -TaskName mysite-web
```

The address must match the actual current Tailscale address; changing it requires a new baked build. If generated dependency links are missing, restore the candidate's existing lock with `pnpm install --offline --frozen-lockfile` **inside its `web/`**, not a parent project or a dependency upgrade.

**Rollback:** saved original actions and full task XML are at `%LOCALAPPDATA%\my_site\perp-site\before-20261122T124809Z\`. Stop only `mysite-web` and `mysite-api`, restore their `Execute`/`Arguments`/`WorkingDirectory` actions from `original-actions.json` with `New-ScheduledTaskAction` / `Set-ScheduledTask -Action`, then start API and web. Their old canonical source/build and all real stores were preserved. Do not re-register tasks, change principals/security, delete caches or restore historical data over current records.

Actual-site proof and source/rollback receipts: selected Perp taskfolder `harness/site-activation/`. Four real BTC charts, ETH/full history and range controls passed on the published URL; no decision writes. Validated archive/marker reads allow 30 seconds; controls/decisions remain 10 seconds with explicit timeout errors and no retry. The owner subsequently reported the physical-phone Tailscale-on walkthrough, Tailscale-off refusal and same-Wi-Fi LAN refusal all good; machine checks corroborated listeners only on the Tailscale address and failed PC-side LAN/localhost probes. This is owner-reported phone evidence, not automated phone control or a new application-login guarantee; CORS is not authentication. No real model/trigger, public access or redistribution approval is implied.

### justowling brand publication (24-11-26)

The same private site now serves **justowling** with persistent Paper/Dusk selection, the original animated owl, local licensed fonts and warm semantic chart/shell styling. Operational repo/task/store names are intentionally unchanged.

- Source commit `ac22490183dc1feeea3c6448ffee3746f484631f`, web tree `73fd4dd9d85c5c9c2dc76da22ae7350abe4b71fe`, build `vPjAiwMhmiZIzYFgsb0Hg`, marker `dirty:false`. The normal matching-source/startup guards passed.
- Only web restarted. API PID20692 and both Tailscale-only listeners were preserved. No collector/config/store/security change, real model or confirmation; registry remains empty.
- Actual served brand, stored palette across reload/navigation, finite animation, keyboard focus and real four-pane Perp/3M behavior at375px passed without console/page errors or write attempts. No fixture API is baked into this build.
- Prior working `.next` and island assets, task actions, publication result and private full browser receipt are under `%LOCALAPPDATA%\my_site\perp-site\before-justowling-2026-11-24T17-21-58-168Z\`. Preserve source/build alignment when rolling back; do not restamp an old bundle under a different web tree.
- Stop the known web listener before rebuilding: stopping its Scheduler wrapper alone can leave the child Node listener alive. The command above now uses the existing bounded `Stop-WebPortListener` helper after stopping `mysite-web`.

### Configurable direction system (25-11-26)

The homepage direction area now has an actual Python rule engine and private configuration/confirmation workflow, not the fictional design-study lookup. Paper/Dusk styling and the research routes are preserved.

- **First use:** choose **Configure model** on `/`. Select real source observations for Cycle/HTF/MTF/LTF, set contribution switches, positive weights, decision boundaries and each horizon's Cycle influence. All mathematical settings are explicit; there is no installed default market model. Select and confirm each input reading in its inspector. Optional numeric-threshold suggestions remain pending until explicitly confirmed or overridden.
- **Data:** the cache-only catalogue offers BTC closed daily/weekly/monthly/quarterly/yearly closes, period changes, SMA-12 distance and existing RSI-14; aligned closed weekly ETH/BTC; and archived monthly liquidity/dollar/stablecoin observations plus weekly BTC dominance. Each definition shows its actual availability, period, transform and observation date. Missing/incomplete periods and too-short indicator histories are unavailable, never zero or shortened lookbacks. This does not integrate missing Global M2/TOTAL or promise all definitions currently have data.
- **Rules:** baseline is the weighted mean of every contributing confirmed input. A missing enabled input blocks the lane; it is not silently dropped. Horizons add their explicitly configured signed Cycle influence and clamp to [-1,1]. Boundary/middle-band semantics are explained in the editor. These are owner-configured rule balances, not validated market forecasts, confidence or returns.
- **Decisions:** source and configuration revisions are checked before append. Another view or a changed observation returns409, preserving an unsaved draft rather than overwriting it. Changing input source/suggestion rules unbinds that input; changing weights/context creates a new version without rewriting old results. Revocation, pending/rejection, missing and stale states are visible. Dated prior results retain their original rule version and are never drawn as current.
- **Perp:** only the existing confirmed-and-approved hand-over is imported. Every eligible source model remains separate with its actual data day, confirmation date and confirmed version. No second confirmation, invented expiry, combination, upper-reading feedback or automatic model approval. The deployed Perp module registry remains empty until real model definitions are separately installed/approved.
- **Private store:** `SCREENER_DIRECTION_DB_PATH`, default `%LOCALAPPDATA%\my_site\direction\history.sqlite3`. The durable published API launcher pins this path; canonical market caches, collectors and existing Perp history are unchanged. GET does not create the store. SQLite transactions, append-only triggers and hash-linked records protect against lost updates/accidental edits; they are not authentication against a machine administrator. The app retains the existing Tailscale trust boundary, not a new login.
- **Recovery/backup:** never delete, truncate or automatically repair unreadable history. Preserve the original database; stop the API before copying it to a separate dated backup (or use SQLite's online backup API). Keep owner records outside Git. Restoring a historical database over newer owner decisions requires an explicit owner recovery decision; a web/API rollback does not require restoring data.
- **API:** `GET /api/direction`, `GET /api/direction/history?before=<sequence>&limit=<1..50>`; explicit JSON `POST /api/direction/config`, `/refresh` and `/inputs/{id}/reading`. All writes carry `expected_revision`; input decisions also carry the displayed `source_token`. Only the owner's UI actions write real model history.
- **Published receipt:** source `72b155ff196a9a178af4731f12965579cd8c6557`, web tree `1edd956d48a4063f59ba148e72ce80e30597e25a`, build `WcbrG-9FUd04I41qKdNOb`, clean marker. API and web restarted through the existing tasks; normal startup guards passed and both listeners remain Tailscale-only. Actual served homepage/data/history/editor/palettes/owl and existing four-pane Perp passed without owner-decision writes. Private receipts, prior `.next`/islands, old API source archive and launcher/task actions are under `%LOCALAPPDATA%\my_site\perp-site\before-direction-2026-11-25T07-24-12-367Z\`. Preserve source/build alignment on rollback; never restamp an old bundle under another web tree.

### Bitcoin Context private publication (26-11-26)

**Live:** `http://100.112.66.11:3000/bitcoin-context`. This is the independent HTF evidence method, not a faithful BitcoinBottom replica or validated forecast. All sixteen current components passed on crypto data day **2026-11-25**; distinct weekly/monthly, OFR and ETF measurement dates remain visible. Detailed ledger/history are separate from the homepage; its catalogue has one optional HTF-only source. No direction rules, confirmed readings or real Perp models were installed.

- Owner interactively selected `deploy_and_daily`: existing private-site deployment and `mysite-htf-refresh`, daily **12:30 UTC year-round**, plus current-user logon and missed-run catch-up. No public access, firewall/Tailscale-policy change, account, payment or elevation.
- Source commit `3b8e44e89894f97d4c00f4baa3bd41bdbb2a9b07`, web tree `552dcdca41e9c8f508f0d491a291238ab82de6f4`, build `UUqvrA0BVjAWx1RX3wpor`, `dirty:false`. Normal matching-build and served-build smoke passed. API/web restarted through their existing tasks; listeners verified only on `100.112.66.11:8000` / `:3000`. Shared deploy config and existing collector task actions were not retargeted.
- The durable API launcher now pins `SCREENER_HTF_ROOT = %LOCALAPPDATA%\my_site\htf`. Initial **actual full acquisition** succeeded, retaining 5,975 dated cuts outside Git. The subsequent real Scheduler-launched bounded tail pass succeeded with **LastTaskResult 0** and unchanged semantic identity; it retained the already-budgeted ETF observations rather than making another ETF query.
- Task action: Windows PowerShell `-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "C:/Users/jamir/Documents/my_site-perp-stance-s1/deploy/run-htf-refresh.ps1" -RepoRoot "C:/Users/jamir/Documents/my_site-perp-stance-s1" -HtfRoot "C:/Users/jamir/AppData/Local/my_site/htf"`, working directory the same published checkout. Current user/Interactive/Limited, `IgnoreNew`, 30-minute execution limit, StartWhenAvailable, no wake, no automatic retries. No password or SYSTEM account. The exported offset-aware boundary is `2026-11-27T13:30:00+01:00` (12:30 UTC); Windows reported the next run at **2026-11-27 12:30:30 UTC**. Actual future calendar/logon firing is not yet observed. The PC must be on with this user logged in; it is not a 24/7 freshness promise.
- Logs: `%LOCALAPPDATA%\my_site\logs\htf-refresh.log`, `htf-refresh.last.stdout.log`, `htf-refresh.last.stderr.log`. Data/checkpoints stay in the private HTF root; the cross-root rolling ETF attempt ledger is `%LOCALAPPDATA%\my_site\htf-budget\budget.sqlite3`. Never reset it, retry a 429 or move roots to bypass the budget. Collector commands/resume and method limitations: `api/scripts/BOOTSTRAP.md` §13.
- Actual published Paper/Dusk at 1440px/375px: no measured contrast failure, undersized text or page overflow across 470 painted text nodes per scenario. The source was selectable in an unsaved HTF editor and absent from Cycle; closing it preserved null config/empty inputs and the exact existing direction DB hash. Zero browser HTTP writes/page errors/external requests. Existing Perp rendered four panes/eight canvases; old funding/OI staleness remains explicit, not falsely refreshed by this unrelated collector.
- The first build failed on a missing generated Vite link. `pnpm install --offline --frozen-lockfile` in this checkout's `web/` restored the existing locked links without upgrades; the subsequent island/production build passed. Do not count the failed attempt as a passing build. A browser automation selector initially mistook the source-library disclosure for a button; the actual summary was then used successfully. No product behavior was changed for that selector.
- **Historical limit remains:** only eight valid full-sixteen daily cuts in the retained revised history. Different pre-ETF coverage, missing observations, revisable proxies, 150d/oracle valuation and legacy-price rights qualifications remain visible. This operational acceptance is not predictive, point-in-time, legal or comprehensive accessibility certification. Physical phone/network drills were not rerun.

**Private receipt / rollback:** `%LOCALAPPDATA%\my_site\perp-site\before-bitcoin-context-2026-11-26T19-36-12-094Z\` retains the previous `.next`, island assets, API/web launchers/task XML/actions, matching prior `api`/`web`/`deploy` source archive at `72b155ff196a9a178af4731f12965579cd8c6557`, screenshots, new task XML and `bitcoin-context-publication.json`.

To roll back, first stop/disable only the new `mysite-htf-refresh` task. Preserve its private data/budget and all owner histories. Use a **separate source checkout/worktree at the prior commit** with matching locked dependencies and the saved build/islands; retarget only the existing API/web launchers/actions to that matching source, retaining all canonical cache/decision paths and the Tailscale bind. Stop only their known listeners, then run the normal freshness/smoke guards. Never copy/restamp the old bundle under the new web tree, overwrite unrelated working-tree edits, restore old owner records, or re-register all tasks. The raw source archive is a recovery backup, not itself a Git worktree or ready-to-run dependency installation.



### Historical comparison publication (27-11-26)

The same `/bitcoin-context` page now overlays **Core13 research history** and retained **BTC PriceUSD**. Original full-16/pre-ETF-14 values, gaps and the Direction source identity are unchanged. Core13 consistently excludes OFR and both ETF factors; it is a distinct fixed-membership benchmark, not recovered full-model data or a new Direction input.

- Release `008e8564ced3c8dc39248f89acf655ffd41e9528` added the comparison; final mobile tick correction `c0e26dd0eb46dee55d994a93c6e6b0bf67d49c69`. Served web tree `6da056fb53291e4bbd6916e2fd3a8c157bcb1b8a`, build `abFR56QwuaFrCiXU1v35F`, clean marker. Normal island/Next production builds passed. Both listeners remain Tailscale-only; no new API root/principal/collector/security setting.
- One full **offline** replay materialized the additive comparison artifact from retained data; a compatible one-day tail replay also passed. Primary method/evidence identity, all 5,975 historical primary points and actual collection timestamp stayed unchanged. No provider query or budget reset. There are 4,211 valid Core13 days, 2015-05-17–2026-11-25; the earlier technical warmup is still unavailable. All plotted daily prices match retained Coin Metrics fixings.
- Actual served Paper/Dusk at 1440/375px in Dutch-Belgian locale: all traces present; primary-unavailable/Core13-valid date inspection, exact paired price, keyboard next day, range reset, series controls and log/linear price-only scaling passed. Final four scenarios each checked 550 painted text nodes with no measured contrast, small-text or page-overflow failures. Mobile price ticks were observed wrapping; redundant currency prefixes were removed from ticks (USD remains explicitly labelled) and final one-line fit was measured in both palettes/widths.
- The initial frontend run had seven passes and four US-format assertion failures. Those incidental currency-string assertions were removed; selected UTC-day/numeric-price pairing is checked through semantic `<data value>`, preserving the user's locale. The four affected cases then passed, as did TypeScript. Focused comparison/store/evidence/direction tests: **80 passed**, two existing dependency deprecation warnings. No broad suite or physical-phone drill.
- Existing owner configuration/version/revision, source version/token and the exact private direction DB hash were preserved. Core13 is absent from its catalogue. Zero browser HTTP writes/page errors/external requests. Only the HTF refresh task was temporarily disabled for migration, then re-enabled **Ready**, unchanged Limited/no-wake/no-retry action and 12:30 UTC + logon settings. Its next readback was 2026-11-27 12:30:30 UTC; this update did not claim to observe that future firing.
- Recovery research did not find authenticated missing observations in the checked official/archived resources. See the selected source REF; do not call recovery impossible or present the fixed13 line as recovered data. The overlay is visual revised-history comparison, not a causal strategy backtest.

Private rollback/proof: `%LOCALAPPDATA%\my_site\perp-site\before-bitcoin-history-2026-11-27T05-35-46-907Z\` holds the prior matching source archive/build/islands, prior HTF pointer, comparison and actual browser receipts/screenshots. Use the source/build-aligned rollback procedure above, never overwrite newer owner records. Old API readers ignore the additive comparison artifact; no HTF/owner-history restoration is required. Raw datasets/receipts remain outside Git; only source/docs were committed locally, not pushed.

### Bitcoin Context log-price correction (27-11-26)

The published chart now uses one existing D3 USD scale for prices, cursors and ticks; labels on both axes occupy their actual plotted coordinates. Log padding is proportional to the raw prices, not the full logarithmic span. This corrects the inflated upper bound and misleading label placement without changing any retained price or score.

- Final source `31efd21d679c474e406c5c6e203a0db5e706f25f`, web tree `b69632cd0c1b8af2da3cd789f0b5ef5208b5f48c`, build `8X4O96BZVvXZxSCoQX7Uu`, clean served marker and normal freshness guard verified. Only the web task/listener was restarted; API remained running and both listeners bind only `100.112.66.11`.
- All 12 focused chart tests and TypeScript passed. Actual served Chromium checked 16 combinations of Paper/Dusk, 1440/375px, whole/year history and log/linear scale: USD label/cursor geometry agreed with independent source-price arithmetic, score paths stayed unchanged and no invalid coordinates/overflow occurred. Four contrast/size scenarios each checked 555 painted text nodes without measured failures. Initial browser acquisition timed out; actual reload and final scenarios passed, with no timeout/retry relaxation.
- All 5,975 retained primary days and daily price fixings, the complete Context response and owner configuration/version/revision/inputs/source tokens/private Direction DB hash remained unchanged. Zero browser HTTP writes, page errors or external requests. HTF task remains enabled/Ready; no BGeometrics data API attempt, budget reset or collector action. A bounded official Coin Metrics reference query checked the price without changing the retained series.
- Deeper OFR and ETF archive/mirror/provider-GitHub research recovered no compatible missing observations. The available ETF holdings levels are not reported net flows and were not imported. Full evidence, revision/permission boundaries and bounded-negative-result qualifications are in the selected source REF.

Rollback/proof: `%LOCALAPPDATA%\my_site\perp-site\before-btc-log-axis-2026-11-27T06-24-21-449Z\` contains the prior matching source archive at `321d1847`, `.next`/islands and private before-state/final browser receipts/screenshots. Follow the source/build-aligned rollback procedure above; no HTF/owner-history restoration is needed for this display-only change. No raw dataset or private receipt was committed; no push or public exposure. Physical phone, predictive validation and strategy simulation were not exercised.


## What Tailscale does and does not protect

| Protects | Does not protect |
|---|---|
| Only devices signed into your Tailscale account can reach the app. | Anyone who gets into your Tailscale account reaches the app: turn on two-factor sign-in and device approval in the Tailscale admin console. |
| Traffic between your phone and PC is encrypted. | The app itself has no login. Anything on your tailnet can read it and edit the watchlist. |
| The app has no listener on your home network or the internet (it binds the Tailscale address only). | A future change that binds 0.0.0.0 would undo that — the scripts and tests forbid it (not allowed). |

## Setup (first time)

Run these in a normal (not admin) PowerShell in the repo root. `<ip>` is your Tailscale
address from B1. Condensed from the plan's Section B; report results back when done.

| Step | Do | Expect |
|---|---|---|
| B0 | `git pull --ff-only`; read the box above and the table above. | Pull ok. |
| B1 | Install Tailscale for Windows, sign in. `& "C:\Program Files\Tailscale\tailscale.exe" ip -4` | One address starting `100.` |
| B2 | Install the Tailscale phone app with the SAME account. `& "C:\Program Files\Tailscale\tailscale.exe" status` | PC and phone listed. |
| B3 | `(Get-ChildItem api\data\cache -Recurse -File \| Measure-Object Length -Sum).Sum / 1MB` | A size in MB (informational). |
| B4 | `New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\my_site"; Copy-Item deploy\config.example.psd1 "$env:LOCALAPPDATA\my_site\deploy.psd1"`, then edit `RepoRoot`, `UvPath` (`where.exe uv`), `PnpmPath` (`where.exe pnpm`), `TailscaleExe`. Leave `CacheRoot`/`WatchlistPath` empty. | Absolute paths filled in. |
| B5 | `Get-ChildItem deploy\*.ps1 \| ForEach-Object { $e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$null,[ref]$e); "$($_.Name): $($e.Count) errors" }` | Every script: `0 errors`. Otherwise stop and send the output. |
| B6 | `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-api.ps1 -DryRun` (and `start-web.ps1 -DryRun`) | Host is your `100.x.y.z`; `SCREENER_CORS_ORIGINS=http://<ip>:3000`. |
| B7 | `cd web; pnpm install --frozen-lockfile; cd ..; powershell -NoProfile -ExecutionPolicy Bypass -File deploy\build-web.ps1`, then `Select-String -Path "web\.next\static\*" -Pattern 'http://100\.' -Recurse -List` | Build ok; at least one file contains `http://<ip>:8000`. |
| B7b | Empty-cache probe on loopback with temp dirs (full commands in the plan). | Every endpoint 200; `/api/pairs` says `results_unavailable`. |
| B8 | Window 1: `start-api.ps1`; window 2: `start-web.ps1` (same `powershell ... -File` form). `Invoke-RestMethod "http://<ip>:8000/api/health"`; open `http://<ip>:3000/pairs`. | `status ok`; page loads. |
| B9 | Phone, Wi-Fi off, Tailscale on: `http://<ip>:3000/screener`. | Page and data load. On timeout, see "Firewall (only if B9 times out)". |
| B10 | `netstat -ano \| findstr ":8000 :3000"`; `Invoke-WebRequest "http://<PC LAN IP>:8000/api/health" -TimeoutSec 5`; phone with Tailscale off. | Only `<ip>:8000` / `<ip>:3000` listening, never 0.0.0.0; the LAN request and the Tailscale-off phone both fail. If not: stop, do not register tasks. |
| B11 | `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1`; `Get-ScheduledTask mysite-* \| Select TaskName,State` | Both tasks, state Ready. |
| B12 | Reboot, log on, wait 2 minutes, `Invoke-RestMethod "http://<ip>:8000/api/health"`; read `api.log`. | `status ok`; the log shows the stage A pull result. |
| B13 | Downtime drill: power off across a UTC midnight; see "After downtime" below. | Newer bot commit pulled; screens honest. |
| B14 | Watchlist persistence through the API (there is no add-coin button in the web app). This writes your REAL watchlist: `Invoke-RestMethod -Method Post -Uri "http://<ip>:8000/api/watchlist" -ContentType "application/json" -Body '{"symbol":"ZZTEST"}'`; `Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api`; `Invoke-RestMethod "http://<ip>:8000/api/watchlist"`; clean up with `Invoke-RestMethod -Method Delete -Uri "http://<ip>:8000/api/watchlist/ZZTEST"`. | `ZZTEST` survives the restart; gone after cleanup. |
| B15 | Sleep 10 minutes, wake, reload from the phone. | Loads; if not, `Start-ScheduledTask mysite-api; Start-ScheduledTask mysite-web`. |

## Moving to a different PC (cache migration)

**TL;DR** — Clone the repo on the new Windows PC, install prerequisites, copy gitignored
cache paths off the old PC, then **recreate `deploy.psd1` and re-run `deploy\build-web.ps1`**
so the new machine's Tailscale address gets baked in. Never copy `web\.next`, `.venv` or
`node_modules`. Most caches can be rebuilt; Hyperliquid perp snapshots and the local confirmation
history are irreplaceable. Copy `api\data\cache\perp\` and, when present, `api\data\local\perp\confirmations.jsonl`.

Use this section when the app moves to a **different** machine than the one that first held
the caches. The ordinary first-time setup above assumes the repo and the caches already live
on the same PC; that assumption does not hold for a migration.

### Copy these (they are gitignored — a `git clone` does NOT bring them)

| Path | What it is | Needed by |
|---|---|---|
| `api\data\cache\perp\` | **Irreplaceable, forward-only Hyperliquid BTC/ETH snapshots.** Copy intact; missed history cannot be regenerated. | `/perp` |
| `api\data\local\perp\confirmations.jsonl` | **Private, irreplaceable owner confirmations/rejections/approvals.** Stop the API before copying; preserve the exact file, never combine histories. Absent is normal with no models or decisions. | `/api/perp/models`, `/api/perp/history`, `/api/perp/handover` |
| `api\data\cache\ohlcv\` | Price bars, including the one-time deep history (~2,230 daily bars back to about 2020-08-19) | `/screener`, `/pairs` |
| `api\data\cache\liquidity\` | FRED macro series | `/regime` |
| `api\data\cache\pairs\` | Precomputed pair statistics + `provenance.json` | `/pairs` |
| `api\data\watchlist.json` | Your screener watchlist | `/screener`, `/api/watchlist` |
| `api\data\cache\narrative\coingecko_trending.parquet` | **Optional.** The one gitignored file in `narrative\`; reference-only (it is excluded from the narrative composite) | `/narrative` (reference column only) |

### Do NOT need copying — a `git clone` already brings them

`api\data\cache\liqtide\`, `api\data\cache\narrative\` (every file except the one named
above), `api\data\cache\onchain\`. These are git-tracked, so the clone on the new PC has
them already.

### Do NOT need copying — dead weight

`api\data\cache\legs\`. Nothing reads it, and the code that wrote it has been removed, so an
existing folder is leftover data. Skip it.

### MUST NOT be copied — rebuild these on the new PC instead

```
+---------------------------------------------------------------------------------+
| THE BIG MIGRATION TRAP — do NOT copy `web\.next`                                |
|                                                                                 |
| The web build has the OLD PC's Tailscale address baked into it, because          |
| NEXT_PUBLIC_API_BASE_URL is inlined by `next build` (it is not read at start-    |
| up). The new PC gets a DIFFERENT Tailscale address, so a copied `web\.next`      |
| would leave every page calling an address that is no longer the API.            |
|                                                                                 |
| You MUST re-run `deploy\build-web.ps1` on the new machine, and you MUST          |
| recreate `%LOCALAPPDATA%\my_site\deploy.psd1` with the new machine's absolute    |
| paths. Copying the old config file is not enough.                               |
+---------------------------------------------------------------------------------+
```

Also never copy: `.venv\` (recreate with `uv sync --project api --frozen --group xreader`), `node_modules\`
(recreate with `pnpm install --frozen-lockfile`), any `__pycache__\`, and
`web\tsconfig.tsbuildinfo`. They are machine- and path-specific.

### Why a copied cache works at all (portability)

No persisted cache file stores an absolute path, so a copied cache works at any repo
location on any machine. `api\data\cache\pairs\provenance.json` holds only `computed_at`,
`universe`, `per_coin_last_bar_date`, `per_coin_bar_count`, `statsmodels_version` and
`eg_autolag` — no paths.

**The one data-level gotcha:** `/pairs` serves `computation_status: stale` (flagged, not
wrong) if the new machine's installed `statsmodels` differs from the version the copied
results were computed with, or if the OHLCV bar counts change. `api\uv.lock` pins
statsmodels **0.15.0** exactly, so `uv sync --project api --frozen --group xreader` reproduces it and a copied
`pairs\` cache stays `fresh`. If it ever reports `stale` anyway, one run of
`uv run --project api python -m api.scripts.compute_pairs` (about 56 seconds) fixes it.

### New-PC prerequisites

git, uv, pnpm + Node, Python 3.12 (`api\.python-version`), Tailscale. Then
`uv sync --project api --frozen --group xreader` and `cd web; pnpm install --frozen-lockfile`. (`uv sync` is
exact: leaving out `--group xreader` uninstalls the owner's xreader group. `uv run` does not remove anything.)

### If the data root holds a research lake

`deploy\migrate-data-root.ps1` does not copy a lake: it only moves the old repo folders. To move a data root that holds one:

1. Stop every `mysite-*` task on the old machine. The lake's catalog is a live SQLite file and must not be copied while it is open.
2. Copy `lake\`, `archive\` and `state\` from the old data root to the new one, whole.
3. On the new machine run `uv run --project api python -m api.scripts.install_duckdb_extensions` once.

The lake opens in its new folder without further steps: every connection states the folder itself.

### Migration steps, in this order

Order matters: the Tailscale address must exist on the new PC **before** the config is
written, and the config must be written **before** the web build. Copy with **both services
stopped on the old PC** so nothing is mid-write.

| Step | Do | Expect | If it fails |
|---|---|---|---|
| M0 | On the OLD PC: stop both services — `Stop-ScheduledTask mysite-api; Stop-ScheduledTask mysite-web` — and close any foreground windows. | Nothing is writing to `api\data`. | A process lingers: `Get-Process uvicorn,node -ErrorAction SilentlyContinue \| Stop-Process` |
| M1 | On the OLD PC, record what you are about to copy: `foreach($d in 'ohlcv','liquidity','pairs'){ $f=Get-ChildItem "api\data\cache\$d" -Recurse -File; "$d files=$($f.Count) MB=$([math]::Round(($f \| Measure-Object Length -Sum).Sum/1MB,2))" }` | Three lines with non-zero file counts. Write them down — M6 compares against them. | A count of 0 means that cache was never built on this PC; see "If a copy is missed" below. |
| M2 | On the NEW PC: install git, uv, pnpm + Node, Python 3.12, Tailscale. Then `git clone <your repo URL>` and `cd` into it. | The repo exists; `git log -1` shows a recent commit. | A tool is missing: `where.exe uv` / `where.exe pnpm` print nothing — install it before continuing. |
| M3 | On the NEW PC: `uv sync --project api --frozen --group xreader`; then `cd web; pnpm install --frozen-lockfile; cd ..` | Both finish without error. | Network error: retry; these need internet. |
| M4 | Copy from the OLD PC to the NEW PC (USB drive, `robocopy` over the tailnet, or any file transfer): `api\data\cache\ohlcv\`, `api\data\cache\liquidity\`, `api\data\cache\pairs\`, `api\data\watchlist.json`, and optionally `api\data\cache\narrative\coingecko_trending.parquet`. Copy nothing else from `api\data`. | The five paths exist on the new PC. | No `watchlist.json` on the old PC: `Copy-Item api\data\watchlist.example.json api\data\watchlist.json` (BTC, HYPE, ETH, SOL). |
| M5 | On the NEW PC: install and sign into Tailscale with the SAME account, then `& "C:\Program Files\Tailscale\tailscale.exe" ip -4` | One NEW address starting `100.` — it is **different** from the old PC's. Write it down. | Empty or error: not signed in — use the tray icon. |
| M6 | Verify the copy arrived: re-run the M1 command on the NEW PC and compare. | The same file counts and sizes as M1. | A mismatch: re-copy that folder; a partial copy is worse than none. |
| M7 | Create the config fresh for THIS machine: `New-Item -ItemType Directory -Force "$env:LOCALAPPDATA\my_site"; Copy-Item deploy\config.example.psd1 "$env:LOCALAPPDATA\my_site\deploy.psd1"`, then edit `RepoRoot` (`(Get-Location).Path`), `UvPath` (`where.exe uv`), `PnpmPath` (`where.exe pnpm`), `TailscaleExe` (from M5). Leave `CacheRoot`/`WatchlistPath` empty. | Every path is absolute and points at the NEW machine. | Do not reuse the old PC's file verbatim — its paths and address are wrong. |
| M8 | Rebuild the web app so the NEW address is baked in: `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\build-web.ps1`, then `Select-String -Path "web\.next\static\*" -Pattern 'http://100\.' -Recurse -List` | At least one file contains the NEW `http://<new ip>:8000`, not the old one. | The old address appears: you copied `web\.next` — delete it (`Remove-Item web\.next -Recurse -Force`) and rebuild. |
| M9 | Continue with the ordinary setup from **B5** above (parse check, dry run, start, reachability, Task Scheduler), then run the migration verification below. | As documented in B5-B15. | As documented there. |
| M10 | Decommission the OLD PC once the new one works: `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1 -Remove` on the OLD PC so it stops serving, then sign the old PC out of Tailscale (or remove that device in the Tailscale admin console). | The old PC has no tasks and is no longer on the tailnet. | A task is stuck: remove it from Task Scheduler by hand. |

### Verify the copied data actually arrived

Run these on the NEW PC with the API started (after B8). They prove the caches are being
read, not just present.

| Check | Command | Expect | If it fails |
|---|---|---|---|
| Pairs cache is live | `(Invoke-RestMethod "http://<new ip>:8000/api/pairs").computation_status` | `fresh`. Not `results_unavailable` (the `pairs\` copy did not arrive) and not `stale`. | `results_unavailable`: re-copy `api\data\cache\pairs\`. `stale`: check `statsmodels` (`uv run --project api python -c "import statsmodels; print(statsmodels.__version__)"` should print `0.15.0`), then run `uv run --project api python -m api.scripts.compute_pairs`. |
| Regime cache is live | `(Invoke-RestMethod "http://<new ip>:8000/api/regime/components").grid_dates.Count` | A number well above 0. | 0: `api\data\cache\liquidity\` did not arrive — re-copy it. |
| Price cache is live | Open `http://<new ip>:3000/screener` | Coin panels render with price history. | Empty or unavailable panels: `api\data\cache\ohlcv\` did not arrive — re-copy it. |
| Watchlist is yours | `Invoke-RestMethod "http://<new ip>:8000/api/watchlist"` | Your own coins, not just the four defaults. | Only the defaults: `api\data\watchlist.json` did not arrive. |

### If a copy is missed, or the old PC dies

The old PC may hold caches that cannot be rebuilt with equal history. In particular, the
forward-only Hyperliquid perp snapshots and local confirmation history are irreplaceable. Copy
`api\data\cache\perp\` and, when present, `api\data\local\perp\confirmations.jsonl` before retiring
the old machine. Other caches can be regenerated, though a fresh deep price-history fetch may
not reach as far back. The scripts below rebuild only regenerable caches, not confirmations:

1. `uv run --project api python -m api.scripts.refresh_cache` — shallow OHLCV (about 500 bars).
2. `uv run --project api python -m api.scripts.backfill_pairs_universe` — the one-time deep OHLCV fetch. Never part of any automatic path.
3. `uv run --project api python -m api.scripts.backfill_primaries` — FRED series for `/regime`.
4. `uv run --project api python -m api.scripts.compute_pairs` — derived pair statistics (run last).

For the watchlist on this branch, copy the example:
`Copy-Item api\data\watchlist.example.json api\data\watchlist.json` (BTC, HYPE, ETH, SOL).
The scripted bootstrap (`api/scripts/bootstrap_watchlist.py`) and `api/scripts/BOOTSTRAP.md`
are available once P1 merges — they do not exist on this branch, and their commands are
deliberately not copied here.

**Unverified, which is exactly why copying is preferred:** whether a fresh deep fetch on the
new machine reaches the same roughly 2020-08-19 Hyperliquid daily-history floor. That floor
looks server-side but has never been confirmed against Hyperliquid's own documentation (an
existing known gap). A rebuild might therefore give you less price history than the copy
would have.

## Building the web app: the rebuild rule

`NEXT_PUBLIC_API_BASE_URL` is baked into the web app when it is built, not read when it
starts. So:

- Always build with `deploy\build-web.ps1` (it sets the variable first and prints the baked URL).
- If your Tailscale address changes, or you switch to a MagicDNS name, **rebuild**. A restart is not enough.
- If a `git pull` changes anything under `web\`, rebuild before the change appears. `start-web.ps1` now refuses a stale build (exit 4).

A build without the variable silently falls back to `http://127.0.0.1:8000`, which on your
phone means the phone itself — every panel would fail.

## Restarting safely after a web change (R12 guards)

Normally `scripts\pc-sync\sync-main.ps1` does this for you after each pull that changes
`web\`: it builds into `web\.next-staging` while the old server keeps serving `web\.next`,
then stops `mysite-web`, renames the folders (`.next` -> `.next-previous`,
`.next-staging` -> `.next`), starts `mysite-web` and checks that the new build id is served.
If that check fails it swaps the previous build back, starts it again and sends one Telegram
alert. A failed build changes nothing that is served.

By hand:

1. `Stop-ScheduledTask mysite-web`
2. `git pull --ff-only`
3. `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\build-web.ps1` (builds into
   `web\.next-staging`, then swaps it into `web\.next`; `-StageOnly` skips the swap)
4. `Start-ScheduledTask mysite-web`
5. Read `%LOCALAPPDATA%\my_site\logs\web.log` and look for `Smoke check ok`.

If `start-web.ps1` finds a stale build it builds once itself (under the shared build lock,
at most once per `web\` tree), swaps it in and starts; if that build fails it sends one
Telegram alert and exits 4. A rolled-back build is pinned in
`%LOCALAPPDATA%\my_site\web-rollback-pin.txt` so it may keep serving although `web\` moved on.

Run `start-web.ps1` by hand only while the `mysite-web` task is stopped. If you start a
second copy while the task runs, it stops the running server; the old script then exits
with an error, Task Scheduler restarts it a minute later, and that restart stops your new
server in turn.

What the guards do:

- **Port-scoped stop.** `build-web.ps1` and `start-web.ps1` stop only the process listening
  on the configured web port, by its process id, never by program name. Log lines:
  `Port <p>: nothing listening; nothing to stop.`, `Port <p>: stopping PID <id> (<name>) listening on it.`,
  `Port <p>: still in use after 10s; not continuing.`
- **Build marker and stale refusal.** A successful `build-web.ps1` writes
  `web\.next\static\build-marker.json` (commit, web tree, build id, build time; nothing
  secret), served by the app at `http://<ip>:3000/_next/static/build-marker.json`.
  `start-web.ps1` refuses to start when the marker is absent or the `web\` sources changed
  since the build. Log lines: `Build is current: ...` or
  `Stale build: <reason>. Run deploy\build-web.ps1, then start again.`
- **Smoke check.** `start-web.ps1` runs `next start` as a child process, then polls
  `http://<ip>:3000/` on this PC's own Tailscale address every 2 s for HTTP 200 and the
  marker's build id (from the served marker file, else the page HTML). The default limit
  is 90 s; `start-web.ps1 -SmokeTimeoutSeconds <5..600>` changes it. Log lines:
  `Smoke check ok: <url> returned 200 and build id <id> matches the marker (evidence: marker-file|html).`
  or `Smoke check FAILED: <reason> after <n>s.`

Exit codes of `build-web.ps1` and `start-web.ps1`:

| Code | Meaning |
|---|---|
| 2 | Config error (missing key, bad `WebPort`, bad `-SmokeTimeoutSeconds`). |
| 3 | Timed out waiting for the Tailscale address. |
| 4 | Stale or missing build: run `build-web.ps1`. |
| 5 | The web port was not freed, or its listener is a protected process. |
| 6 | Smoke check failed; the new server was stopped. |
| 7 | The build marker could not be written. |
| 8 | `build-web.ps1`: the staged build could not be swapped into `web\.next` (the old build is left in place). |

A failed build keeps pnpm's own exit code. After a passing smoke check, `start-web.ps1`
exits with the web server's own code when the server ends.

The first start after this change needs one rebuild: there is no marker yet, so
`start-web.ps1` refuses with exit 4 until `build-web.ps1` has run once.

## Starting it automatically (Task Scheduler)

`register-tasks.ps1` creates two tasks that run at **your** logon, as you, without admin
rights, restarting up to 3 times one minute apart if they fail. After a reboot with nobody
logged on, the app is down — that is expected for an intermittently available PC.

Logs: `%LOCALAPPDATA%\my_site\logs\api.log` and `web.log`.

## Collector (separate from the API)

The attention collector (X search and Reddit) used to run inside the API process, so every API
restart interrupted collection. It now runs as its own process:
`python -m api.data.attention_collector`, started by `deploy\start-collector.ps1`. It runs both
sources (two threads, same pacing, budgets and evidence as before) and writes the rotating log
`<cache>\attention\_logs\attention_pc.log` plus `%LOCALAPPDATA%\my_site\logs\collector.log`.

- **The API no longer needs `SCREENER_ATTENTION_PC_WORKER`.** The launcher sets it for the
  collector process only. The API still honours the flag (the old in-API mode), so nothing breaks
  while it is set, but then the API and the collector compete for one collector slot.
- **Only one collector at a time.** Both modes write `<cache>\attention\_pc_state\collector_heartbeat.json`
  every 30 s. A start is refused (exit code 3, log line `another_instance`) while another
  process's heartbeat is younger than 90 s and that process is alive, so the shared Reddit and
  X budgets are never spent twice. A crashed collector leaves an old heartbeat that does not block.
- **Status box.** /narrative, Discovery tab, under the window buttons: `Collector: Running
  (standalone process)` or `Running (inside the API)`, `Stopped (...)` or `Not started`, the start
  time, the heartbeat age, and one line each for X search and Reddit (last unit, pause, stale,
  budget). A missing or unreadable heartbeat never shows as running.
- **Stopping.** CTRL+C (or closing the window) stops it cleanly and marks the heartbeat stopped.
  `Stop-ScheduledTask` ends it hard; the box then reads `Stopped (process not running)`. If the box
  still reads Running after that, the process id is in the heartbeat file:
  `(Get-Content <cache>\attention\_pc_state\collector_heartbeat.json | ConvertFrom-Json).pid`.
- **Code updates.** The collector does not pull. After a pull that changes the collector, restart
  it (the box shows the commit it runs as `code <sha>`).

### Transport identity (B1, 02-11-26; both switches default off, nothing here has been run live)

Two optional keys in the `collector` block of `api\data\attention_queries.json` (absent means the defaults):

- `x_connection_style`: `plain` (default, httpx, one bounded curl fallback per UTC day pool-wide) or `curl`
  (normal browser-like transport for every X client). Changing it needs a collector restart.
  `deploy\start-collector.ps1` reads it, refuses any other value, and sets `TWS_HTTP_BACKEND` to `httpx` or `curl`
  for the collector process only. Global `TWS_PROXY`, `HTTP_PROXY`, `HTTPS_PROXY` and `ALL_PROXY` are still removed
  and still refused by the reader.
- `x_identity_enabled` (default false) with `x_account_identities`: per account label `accept_language`, `region`,
  `timezone`, an exact `impersonation_target` (for example `chrome131`, never an alias) and, for style `plain`, a
  literal `user_agent` of the same browser family. Unknown labels, invalid values and duplicate identities refuse
  startup. Under `curl` the wire user agent is the target's own (the curl backend ignores a supplied one).
- Before the library loads, the selected backend is verified (platform, distribution name and version, wheel tag,
  lock and allowlist hash, install record; the installed binaries are NOT re-hashed). Selected `curl` that does not verify
  refuses startup; there is no curl-on-curl fallback.
- Limitation: in `plain` style the daily curl fallback child sends the target-derived user agent, which may differ in
  version text from the account's literal one; it is used at most once per UTC day for the whole pool.
- Rollback: set `x_identity_enabled` false and `x_connection_style` `plain` (or remove both keys) and restart.
  Proxies and the real-account comparison are not part of B1 and were not run.

### Switchover steps (UNRUN: none of these commands has been run; run them in order)

| Step | Do | Expect |
|---|---|---|
| C1 | Find where the API gets the flag: `[Environment]::GetEnvironmentVariable('SCREENER_ATTENTION_PC_WORKER', 'User')`, and check the window or task that runs `start-api.ps1`. (UNRUN) | `1` if it is a user variable; otherwise it is set in the API window. |
| C2 | Remove it from the API launch environment: `[Environment]::SetEnvironmentVariable('SCREENER_ATTENTION_PC_WORKER', $null, 'User')`, or stop setting it in the API window. Then restart the API: `Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api`. (UNRUN) | The box reads `Collector: Stopped (stopped cleanly)`. Collection pauses until C4. |
| C3 | `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-collector.ps1 -DryRun` (UNRUN) | `SCREENER_ATTENTION_PC_WORKER = 1`, your Reddit stream setting, proxy variables cleared, the `uv run ... api.data.attention_collector` command. |
| C4 | Start it in its own window: `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-collector.ps1` (or register the task below and `Start-ScheduledTask mysite-collector`). (UNRUN) | Log line `attention collector running`; within a minute the box reads `Collector: Running (standalone process)`. Exit code 3 means a collector is still running inside the API: redo C2. |
| C5 | Restart the API again: `Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api`. (UNRUN) | The box still reads `Collector: Running (standalone process)` with the same start time. |

`SCREENER_ATTENTION_REDDIT_STREAM` is inherited as you set it (exactly `1` turns the Reddit stream
on); to keep it for the scheduled task, set it as a user variable:
`[Environment]::SetEnvironmentVariable('SCREENER_ATTENTION_REDDIT_STREAM', '1', 'User')` (UNRUN).

### Scheduled collector tasks (UNRUN)

`register-tasks.ps1` still registers only the API and web app. Use the separate
`register-collector-tasks.ps1` for the collector and daily doctor. It uses
`Register-ScheduledTask -Force`, so repeating registration replaces the definitions.
The actual token SID must match the private policy; never elevate or loosen ACLs
to bypass a refusal. See the owner runbook below before registering.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-collector-tasks.ps1
Get-ScheduledTask mysite-collector,mysite-collector-doctor | Select TaskName,State
```

UNRUN: registration does not start collection. After reviewing the doctor, run
`Start-ScheduledTask mysite-collector`. To remove both definitions, run
`powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-collector-tasks.ps1 -Remove`.
Stop collection first; removing a definition is not a substitute for stopping its process.

## LSE API key (equities prices)

Native Hyperliquid price acquisition is keyless. `LSE_API_KEY` is optional and enables the secondary LSE source; without it, the equities refresh worker still runs. Store a key only if you want LSE data; `start-api.ps1` loads it at every start (an `LSE_API_KEY` already set in the window wins):

1. Copy the key, then run
   `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-lse-key.ps1 -FromClipboard`
   (it checks the key, stores it and clears the clipboard; `-Prompt` types it at a hidden prompt instead).
2. Restart the API: `Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api`.
3. Check: `deploy\set-lse-key.ps1 -Status` (present/absent and length, never the value);
   `api.log` shows `LSE key: from key file`. Remove: `deploy\set-lse-key.ps1 -Remove`.

The key is saved in `%LOCALAPPDATA%\my_site\lse-api-key.dat`, protected by Windows for this
user on this PC only: set it again on a new PC. Never commit, paste or log the key.

## FRED API key

Only the research store's FRED history (`lake_fred_alfred`) needs it; the pages use FRED without a key. Request a free key at
fred.stlouisfed.org (My Account, API Keys), copy it, then:

1. `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-fred-key.ps1` (checks the key, stores it, clears the clipboard; `-Prompt` asks for it instead).
2. Restart the API: `Stop-ScheduledTask mysite-api; Start-ScheduledTask mysite-api`.
3. Check: `deploy\set-fred-key.ps1 -Status`; `api.log` shows `FRED key: from key file`. Remove: `-Remove`.

The key is saved in `%LOCALAPPDATA%\my_site\fred-api-key.dat`, for this Windows user on this PC only. On Linux it stands as `FRED_API_KEY` in
`/etc/my_site/api.env` (0600). FRED's terms ask for the notice at the bottom of every page; do not remove it while the key is used.

## Durable chart markers

The global marker collection is stored in `chart_markers.json` beside the resolved watchlist by default; set `SCREENER_CHART_MARKERS_PATH` to choose another location. Back it up separately from market caches. When moving the deployment, copy the file and configure the new path before startup. A missing file starts an empty collection; corrupt or unsupported state fails closed, with no automatic reset or migration.

## After downtime: pull, then optionally recompute

The recovery sequence is: pull, then optionally recompute.

1. **Pull (automatic, stage A).** Every API start runs `git pull --ff-only`. It only
   fast-forwards; it never overwrites your edits. If it refuses (local edits, divergence, no
   network) it logs why and the app starts on the code it already has. It does not rebuild
   the web app and does not touch any cache file.
2. **Recompute (manual, stage B).** The recompute commands live in `api/scripts/BOOTSTRAP.md`
   (available once P1 merges — that file does not exist on this branch or `main` yet, and
   the commands are deliberately not copied here). Run its recompute steps by hand; never
   run the one-time universe backfill as part of recovery. Until P1 merges, this half of the
   drill is not available.

While caches are behind, chart health reports source-specific current, warning, or unavailable quality; calendar age alone does not determine freshness.

### Stage B gate: do not automate recompute until ALL of these hold

Automatic recompute at boot could be interrupted by a shutdown mid-write and truncate a cache
file that has no git copy. It stays manual until:

1. `uv run --project api python -c "from api.data import cache; import sys; sys.exit(0 if hasattr(cache, '_atomic_to_parquet') else 3)"` exits 0 (P1's atomic write helper `_atomic_to_parquet` exists);
2. `uv run --project api pytest api/tests/data/test_cache_atomic_writes.py -q` passes;
3. P1's resume script exists and is safe to interrupt.

None of the scripts in this folder run any recompute or snapshot job, and a test enforces it.

## Firewall (only if B9 times out)

Windows Firewall may block tailnet traffic even though the app is bound to the Tailscale
address. Only then, in an admin PowerShell, add a rule limited to Tailscale addresses on the
Tailscale interface (it does not open your home network):

```powershell
New-NetFirewallRule -DisplayName "my_site tailnet" -Direction Inbound -Protocol TCP -LocalPort 8000,3000 -RemoteAddress 100.64.0.0/10 -InterfaceAlias Tailscale -Action Allow
```

### Fallback design (not used; documented only)

The rejected alternative is binding 0.0.0.0 (fallback only, not used) plus a firewall rule
scoped with `-RemoteAddress 100.64.0.0/10`. It is weaker: every interface gets a listener and
privacy depends entirely on the rule staying correct. Do not switch to it without asking.

## Rollback

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1 -Remove
Get-Process uvicorn,node -ErrorAction SilentlyContinue | Stop-Process
```

Optionally sign out of Tailscale. Your caches and watchlist are untouched by all of this.

## X account caps, rest and ready (Stage 0)

These optional collector settings default **off** in code; existing query files need no change:

- `x_account_daily_cap`: `null` (no per-account limit), or an integer >= 1. Counts loaded entries per
  account per UTC day, including canaries, curl pages and abandoned attempts. The global read budget remains
  the ceiling. A coin-day already started may cross the account cap; it finishes on that account, and the
  next selection skips that account. If no account is selectable because of caps, X waits for the next UTC
  day as `budget_spent`; an in-flight lock wait takes precedence.
- `x_account_rest_days`: integer >= 0, default `0`. When enabled, a label newly added to an **existing**
  pool state rests from the first collector pass that registers it. Existing labels and first-ever pool
  files are grandfathered. Merely viewing status does not register an account or write state.

After adding a configured label and giving it normal manual use, mark it ready:

```powershell
uv run --project api python -m api.data.attention.twscrape_reader --mark-ready acct_new
```

The command accepts a configured label only and writes an ISO UTC timestamp to `account_ready.json`
in the configured accounts folder, atomically. It does not read cookies, open account databases or
contact X. The file is separate from `attention/_pc_state/x_pool.json`, so a running collector cannot
overwrite the mark. Both gates apply: rest must have elapsed **and** the ready mark must be from a
previous UTC day. The account then joins the next day's canary. Re-marking delays activation until
the next UTC day again; no collector restart is required to read the mark.

The status box reuses the X source's account health list: loaded reads today / cap, state and reason,
rest deadline, ready gate, last use and cookie age. Unknown reads stay unknown until accounting starts;
no cap means **no limit**, not zero. Capacity is a file snapshot of remaining selectable caps versus
global room, queued yesterday coin-days and pending canary pages; older backlog is separate. A
shortfall is in reads, not a promise of coverage: losses and restarts can consume extra reads.
Yesterday's coverage uses the existing completeness evidence: eligible = stored + missing,
exact = stored - capped, estimated = capped. Missing evidence is unknown, never fabricated zero.

Rollback: older versions reject the three added per-account state keys. Before rolling back, with
the collector stopped by the owner, back up the pool file and remove `reads_day`, `reads_used` and
`rest_until` from each account object. Keep the ready marks separately. This change does not deploy,
restart anything, renew cookies, add proxies or enable a browser.

## Perp collector (UNRUN: not registered by any script)

`deploy\run-perp-collector.ps1` runs one pass of `api/scripts/collect_perp.py` and exits. `-Job` accepts `hl-snapshot` (default, S1), `daily` or `backfill` (S2); the script never registers a task. The S1 hourly snapshot job retains its existing behavior and sidecar `_last_run_hl-snapshot.json`.

## B2 private account routes (04-11-26 local cutover; release BLOCKED)

B2 is default off. This section is a configuration/rollback contract, NOT permission
to start/restart the collector or use live routes/providers. Synthetic local smoke
does not establish deployment ancestor ACLs, route quality, provider terms/privacy,
live region accuracy or anti-ban effectiveness. Owner acceptance and the RT4
evidence pack remain mandatory before live operation.

`CollectorQueriesPath` in the private deployment config, or the launcher's
`-QueriesPath`, selects an explicit absolute owner query file. Keep configured-route
queries, policy, assignments, route list and account DBs outside the repository.
The launcher passes that selection explicitly with frozen `xreader`, bounds query
input to 1 MiB, clears ambient proxy/CA variables and freezes the validated backend.
It does not print the private path. Python reloads/validates the strict schema
before constructing clients. Explicit direct/off requires `x_proxy_required=false`
AND `x_proxy_list_path`, `x_proxy_assignments_path`, `x_proxy_policy_path` all null;
partial/invalid/unavailable configured routing never falls back to direct.

Private policy/list/assignment schemas and authoritative resource limits are in
the selected identity-pool PLAN B2 and VALIDATE. Routes are HTTP without credentials
or verified HTTPS with separately supplied authentication; SOCKS is unsupported.
The owner publishes list/assignment replacements atomically and retains opaque
IDs when reordering. Admission verifies the expected unique exit, fresh bounded
Spamhaus/FireHOL raw-body caches and pinned baseline digest before use. Ipapi is
optional/off; without it region is owner-declared for the verified exit, not measured
geolocation. No provider/key/credential belongs in public configuration or state.

Windows requires the actual collector token/service SID as private-root owner,
protected root/file DACLs with exactly service Modify and SYSTEM directory
ReadAndExecute/file Read, and no inherited/unknown ACEs. Ancestors reject untrusted
owners and nonprivileged write/control rights; SYSTEM/elevated Administrators are
outside this threat boundary. Existing ACLs are never automatically repaired.
Ordinary home/TEMP ancestors are not conforming deployment proof. Synthetic tests
compose ancestor policy separately from native protected temporary files.

Configured cookie DBs use the same application-owned hook in collector, fallback
child and `--refresh-cookies LABEL --queries <selected-private-config>`. Both DB
and rollback journal are securely created/verified before SQLite opens. The FIRST
database pragma is verified `main.locking_mode=EXCLUSIVE`, before any recovery-
triggering read; verified `journal_mode=PERSIST` and `temp_store=MEMORY` follow
before migrations/writes. This preserves the verified journal during hot-crash
recovery; no replacement exception exists. WAL, shm, unknown/missing/replaced
sidecars refuse. Transaction/close checks retain identity and ACL. Live-DB
inspection permits its own SQLite writer but denies deletion/replacement; immutable
query/list/policy snapshot handles also deny writing. Exclusive SQLite contention
is bounded by the connection timeout and does not change direct/off DB behavior.

Every pool-state mutation reloads under the one adjacent lock
`<x_pool.json>.proxy-provider-budget.lock`: Windows `msvcrt.locking` or POSIX
`flock`, non-reentrant, bounded acquisition and `finally` release. Nested helpers
carry internal lock ownership. Optional ipapi reserves and atomically persists
one of 899 UTC-day request starts before sending and holds this SAME lock through
the one-shot completion/timeout. No refund/retry/overlap; final 11 seconds defer;
day change between reservation and send refuses without refund. Process death
releases the OS lock but retains the durable charge. A stale collector save cannot
overwrite reservations. Health work has its independent bounded cadence/cap and
does not consume X reads or bypass global/per-account caps.

Before each unit, changed account revisions evict their readers/bootstrap cache,
invalidate admission and queue canaries even with identity disabled. More than
three changes retain pending canaries across bounded batches and preserve
same-day/current-revision successful labels. Mid-unit typed route failures discard
partial samples while spent reads remain charged. Plain style keeps the existing
once/day pool-wide curl fallback; normal curl never falls back to curl or direct.
Child work/HMAC verifier material stays in bounded private stdin only, never
argv/environment/output/persistent storage; replies bind nonce/revision and are
rechecked before adoption.

**Stopped rollback to pre-B2 code (owner action only, UNRUN):** stop all writers,
back up pool state and private files, and remove exactly these seven per-account
keys: `proxy_id`, `identity_revision`, `proxy_health`, `proxy_checked_at`,
`proxy_quarantine_until`, `proxy_reason`, `proxy_changed_at`. Remove the top-level
`proxy_provider_budget`. Preserve all Part A counters/rest/ready marks and parse
strike fields. Do not strip other keys. Restore explicit direct/off config before
starting old code; never point old code at configured private routing. Private
admission/feed caches are not legacy pool state and must not be reused as proof.
Restore the backed-up B2 state/config together when returning to B2; removing the
keys deliberately loses admission/provider accounting and is not an online reset.

Local evidence (not full acceptance): first bounded smoke reported 12 passed /
8 failed / 0 skipped. Corrected failed mechanism cases subsequently reported
8 passed / 0 skipped (12.49 s), including real Windows protected DB/journal
sharing+ACL extraction/reopen with synthetic ancestor composition, real hot-crash
rollback with retained journal identity, actual spawned HMAC current-revision
bootstrap+GraphQL clients, both proxy-scheme curl cancellation, and admission/
provider/cache cases. Full locked backend, web and browser acceptance is owned by
the integration tester and must be recorded separately; these are not live probes.

Additional bounded regression evidence: a later 13-case smoke reported 11 passed /
2 failed (the two direct-child fixtures expected `fail` where existing strict
schema rejection correctly returned `refused`; assertions were corrected to the
exact safe contract). Partial-cleanup smoke also exposed callback socket-set
bookkeeping warnings; native socket membership now remains available until
multi cleanup, and any final callback-installed timer is cancelled. The corrected
9-case smoke reported 9 passed / 0 skipped (18.84 s), covering easy/watcher/timer
cleanup faults through both proxy schemes, exact required/partial direct refusal
and exclusive SQLite contention/release. Native refresh also exercised the
protected DB hook in that preceding smoke. Typed normal/canary/fallback dispatch
smoke separately reported 3 passed (1.43 s). These separate development runs are
not a consolidated acceptance total.

E8 proof-boundary correction: the earlier spawned direct/off predicate unit cases
use an injected search response and do not by themselves prove composed wire/
cursor/accounting behavior. A separate regression now composes parent pool/unit,
the real bounded child runner and spawned entrypoint, real `API.search_raw`,
QueueClient/cookie DB, cursor encoding and both direct TLS client factories. Its
test dependencies select only synthetic endpoint/DNS/trust and a deterministic
transaction-ID parser whose bootstrap still makes a real fixture TLS request.
It asserts continuation, adopted next cursor, retained global/account charges,
pool-wide daily fallback cap and no second child/wire attempt. Four additional
spawned configured/partial/required cases prove an available direct fixture route
is never used. Parent-authorized bounded implementer execution subsequently
reported **5 passed / 0 skipped (30.07 s)** for the composed test plus four negative
modes. A final strengthened child-diagnostic/protocol credential-marker assertion
reported **1 passed (7.22 s)** for the changed composed case; unchanged negatives
were not repeated. Fixture root causes were an incomplete runtime stub, omission
of Windows OS environment variables, a missing private temporary directory, and a
transaction-ID parser mock whose signature violated the pinned compatibility
guard. The corrected test uses real `ProxyRuntime`, the normal OS environment
through the production child allowlist, an existing isolated private temp directory
and the exact bootstrap signature. No production guard was bypassed or relaxed.
Independent consolidated acceptance and live release gates remain separate.

## Route source feeder (free public proxies, EXPERIMENT tier; D-33)

**Feeder UNRUN live; fixture-proven only.** Owner decision 02-11-26: free public proxies
are allowed, with automatic switching when one is down, and no money is spent. Use it
ONLY for disposable accounts: public exits are datacenter or burned addresses, so ban
risk is high. Measured 09-11-26 (home PC, a throwaway script using the feeder's own
prescreen, not the feeder itself): 3 lists gave 5946 candidates; a random 400 passed
0.75% (3), dead hosts dominated the wall time, and 2 of the 3 passers were gone minutes
later. Expect a few dozen live exits per full scan with lives of minutes to hours; the
v2 bank, whole-list scan and pre-emptive replacement below exist for that. Nothing here
changes B2: the collector still admits every route itself.

What it does, per pass (v2, 09-11-26): fetch each `route_source_list_urls` entry (https,
host must be in `route_source_allowed_hosts`, same-host https redirects only, 2 MiB /
50000 lines); keep numeric, public, credential-free HTTP proxies (SOCKS,
HTTPS-with-credentials, hostnames, private addresses and mail/admin ports are dropped)
and merge them into a persistent private candidate **bank** (`<cache_dir>/route_source/
state.json`: per candidate first seen, last ok, ok/fail streaks, exit, country, latency
EWMA, dead-until; at most 20000 entries, unlisted-and-not-live entries forgotten after 3
days). Then ONE scan of the whole bank under `route_source_scan_budget_seconds` (default
240, 10..3600) with `route_source_scan_concurrency` probes in flight (default 96, 1..256)
and a 3 s connect timeout, in this order: assigned routes, never-probed candidates, then
known ones by score. A failure sets dead-until (never-ok: 6 h, once-ok: 30 min; doubling
per failure, at most 24 h) and the scan skips the candidate until then; candidates the
budget did not reach are counted `scan_budget` and come first next pass. Each probe: raw
CONNECT to the policy echo origin with real TLS verification (an intercepting proxy
fails), two echoes that must agree (rotating exits fail), 5 s latency cap, policy
baseline digest (known candidates: one echo of the same exit). The exit country comes
from ipapi.co's keyless JSON through the SAME verified tunnel (at most 60 lookups per
pass, cached 7 days). Then, for exits in an identity country, the **site check**
(`route_source_site_checks`, default `{"x": true, "reddit": true}`): through the same
proxy, verified TLS to `x.com:443` (X labels) or `www.reddit.com:443` (Reddit labels),
`GET /` of the public landing page with no cookies; anything but 200, or a known block
or interstitial marker in the first 256 KiB, makes the candidate unusable for that site
(`reach_x` / `reach_reddit`; rechecked hourly). No paid API and no local GeoIP file are
used.

Assignment: candidates are scored (ok streak, age in the bank, latency, recent
failures); a usable one is verified THIS pass, in the label's B1 identity country (and
timezone when the policy's `metadata_provider` is `ipapi`), site check passed, distinct
exit, not quarantined. Healthy routes are sticky. A managed route is replaced
PRE-EMPTIVELY when the X pool marks it quarantined, its probe failed once
(`probe_failed`), its site check failed (`site_blocked`) or its latency EWMA passed 3 s
(`degraded`), and only by a better-scored usable candidate. All replacements of a pass
are ONE publication (B2 re-revisions accounts on any list change, so changes are
batched); the old exit is quarantined for `x_proxy_quarantine_seconds`, an alert
(`route_replaced`) goes to the status file and an opaque change record (label, old ID,
new ID, reason, time) to the private state. After replacements, the best
`route_source_spares_per_country` usable candidates per identity country are kept as
spares and refilled every pass. A country with no usable candidate (for a needed
replacement, or for its spares) is recorded as `no_spare:<country>`; the failing route
stays and B2 refuses that account: never a home-IP fallback. Lines and IDs of every
other label are carried over unchanged; the list is published before the assignments
and a slot the old file references is never rewritten.

Owner keys (collector block; all default off/empty):

```json
"route_source_enabled": true,
"route_source_list_urls": ["https://raw.githubusercontent.com/<owner>/<repo>/<ref>/http.txt"],
"route_source_allowed_hosts": ["raw.githubusercontent.com"],
"route_source_spares_per_country": 2,
"route_source_scan_concurrency": 96,
"route_source_scan_budget_seconds": 240,
"route_source_site_checks": {"x": true, "reddit": true},
"x_proxy_experiment_labels": ["<disposable x label>"],
"reddit_proxy_experiment_identities": {"<reddit label>": {"region": "US", "timezone": "America/New_York", "accept_language": "en-US"}}
```

Requirements: the three B2 proxy paths are set; X experiment labels need
`x_identity_enabled` (their identity fixes the country); the policy's
`allowed_origins` includes `https://ipapi.co`. Every X label must already have an
assignment unless it is an experiment label, or nothing is published
(`x_labels_unassigned`). Reddit labels are replaced on the feeder's own probe failures
(the Reddit pool's quarantine is not read).

Run (owner; the feeder is the single writer of the two route files while enabled, under
its own lock `<cache_dir>/route_source/state.json.proxy-provider-budget.lock`):

```powershell
uv run --project api --frozen python -m api.scripts.route_feeder --queries C:\private\collector\queries.json --once --dry-run
uv run --project api --frozen python -m api.scripts.route_feeder --queries C:\private\collector\queries.json --once
uv run --project api --frozen python -m api.scripts.route_feeder --queries C:\private\collector\queries.json --coverage
uv run --project api --frozen python -m api.scripts.route_feeder --queries C:\private\collector\queries.json --loop --interval 600
```

`--coverage` is read-only (no network, no lock, no write): verified exits per country
from the bank (last 2 h). Use it to pick identity countries the pool actually has before
naming experiment labels; a `no_spare:<country>` alert means that country is not covered.

Autonomous schedule (UNRUN; owner): `deploy\register-route-feeder-task.ps1` registers
`mysite-route-feeder` at your logon (Interactive, Limited, never elevated; the token SID
must equal the policy `service_sid`, otherwise exit 4 and nothing changes) running
`route_feeder --loop` via uv with the private query path; restart 3 times 1 minute apart,
one instance, no time limit. While `route_source_enabled` is false the loop exits after
writing its status.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-route-feeder-task.ps1 -QueriesPath C:\private\collector\queries.json -IntervalSeconds 600
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-route-feeder-task.ps1 -Remove
```

Run it as the collector's service identity so files are created with the existing
owner/SYSTEM ACL helpers. Output and `<cache>/attention/_reports/route_source.json` carry
counts and codes only; the status `bank` block holds `size`, `verified_live`,
`spares_per_country`, `no_spare`, `last_scan_seconds`, `scanned`,
`oldest_assigned_age_hours`. `collector_doctor` shows `route_source`: PASS
`route_source_off` or `experiment_assigned_N_of_M_spares_K_bank_B_live_L`; UNKNOWN
`route_source_not_run`; WARN when stale (over 26 h) or degraded (`no_spare:<country>`,
`x_labels_unassigned`); FAIL on an error reason.
Rollback: set `route_source_enabled` false (the files stay as last published), run
`register-route-feeder-task.ps1 -Remove` and, if wanted, restore the owner's own
list/assignment files.

## Collector identity pool runbook (owner steps)

**UNRUN on the owner machine.** These are manual owner steps, not authorization
for an agent to log in, create accounts, apply firewall rules, or contact providers.
Keep optional features off until their step below. Fixture success means
CODE-COMPLETE, not LIVE-READY. A failed live gate leaves data missing-not-zero.
The per-account, per-session, in-process CONNECT relay binds only 127.0.0.1,
uses an explicit host allowlist and is NOT a gateway.

### 1. Prepare the private layout and accounts

Use `deploy/examples/private-layout.example.txt` as the layout guide and
`deploy/examples/collector-queries.example.json` as collector-block overrides,
not as a complete query document. Copy the complete committed query file outside
the repository, retain its coin/subreddit definitions, and edit its collector block.
Do not paste the example's `_how_to_use` key into the actual query document.
Use an installed Edge/Chrome executable, not a copied single executable: browser
installations need their companion files. Profiles must be dedicated to collection.

| Owner input | Exact form |
|---|---|
| Private queries | Absolute external JSON path; version 1 query document, strict collector keys |
| Deployment config | `%LOCALAPPDATA%\my_site\deploy.psd1`; `CollectorQueriesPath` points to that JSON |
| X labels | `x_accounts`: array of distinct lowercase `[a-z0-9_]{1,24}` labels, not credentials |
| X database folder | `x_accounts_db_path`: absolute external folder; one `<label>.db` per account |
| Reddit labels/profiles | `reddit_browser_accounts`: `[{"label":"r_acct1","profile":"r_acct1"},{"label":"r_acct2","profile":"r_acct2"}]` |
| Browser | `browser_path`: installed executable absolute path; `browser_profiles_dir`: private external folder |
| X profiles | `x_account_profiles`: object mapping each X label to a unique profile name |
| Routes | All three absolute `x_proxy_list_path`, `x_proxy_assignments_path`, `x_proxy_policy_path`; `x_proxy_required:true` |
| Surface | `reddit_surface_path`: absolute private published JSON; optional separate `x_surface_path` |

Labels and normalized profile names must be unique across both sites. Set
`x_account_rest_days:7`, `reddit_browser_account_rest_days:7` and an appropriate
per-account cap. About four X accounts, six worst case, is the sizing estimate
for this universe, not a coverage promise. The two Reddit accounts created
07-11-26 reach one week on 14-11-26; collector rest and next-day ready gates
still apply. Only the owner creates or logs into accounts.

Run from the repository root in a normal PowerShell:

```powershell
$q = 'C:\MySitePrivate\config\attention_queries.private.json'
$surface = 'C:\MySitePrivate\surface\reddit_surface.json'
$browser = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$cache = 'C:\MySitePrivate\cache'
$env:SCREENER_CACHE_ROOT = $cache
$env:TWS_TELEMETRY = '0'
$env:DO_NOT_TRACK = '1'
$env:TWS_LOG_LEVEL = 'WARNING'
$env:TWS_RAISE_WHEN_NO_ACCOUNT = '1'
uv sync --project api --frozen --group xreader
```

Set the same CacheRoot in deploy.psd1. Never store real values in examples.
Private-root ACLs must satisfy the existing B2 owner/SYSTEM policy, including
ancestors; the doctor refuses unsuitable roots rather than repairing them.

### 2. Load X cookies, ready marks and routes

Use the owner's browser to obtain the cookie string. Read it without echoing or
putting its literal value in shell history; the refresh command's existing
environment boundary is transient. Never put cookies in arguments or logs.

```powershell
$secure = Read-Host 'X cookie string for x_acct1' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $env:X_REFRESH_COOKIES = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    uv run --project api --frozen --group xreader python -m api.data.attention.twscrape_reader --refresh-cookies x_acct1 --queries $q
} finally {
    Remove-Item Env:X_REFRESH_COOKIES -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    $secure.Dispose()
}
uv run --project api --frozen --group xreader python -m api.data.attention.twscrape_reader --mark-ready x_acct1 --queries $q
uv run --project api --frozen --group xreader python -m api.data.attention.reddit_accounts --mark-ready r_acct1 --queries $q
```

Repeat for each configured label. Ready means eligible from the next UTC day,
after rest, not immediate activation. Supply the existing B2 policy/list/assignment
files privately; preserve opaque route IDs, distinct exits across X and Reddit,
the policy's actual user SID, baseline hash and bounded feed caches. Do not
disable `x_proxy_required` to bypass unadmitted or quarantined routes.
Direct/off is only `false` plus **all three route paths null**.

### 3. Establish the daily report baseline

Reports are automatic at pass end; there is no enable switch to invent.

```powershell
uv run --project api --frozen --group xreader python -m api.scripts.attention_daily_report --print
```

Read `<cache>\attention\_reports\daily_report_<UTC-day>.json`.
Eligible must equal stored plus missing; exact and estimated describe stored
data. No evidence means unknown or missing, never an invented zero.

### 4. Review firewall text and admit the browser

The owner chose firewall containment and accepted CE-1/CE-2 profile exceptions.
This is not yet proof of installed-browser containment. Keep the sandbox enabled.
Generate text without changing any firewall state:

```powershell
uv run --project api --frozen --group xreader python -m api.scripts.browser_firewall_rule --program $browser
# For a dedicated Windows user, add --user 'MACHINE\collector'.
```

Review the output. The rule affects EVERY use of that executable unless scoped
to a dedicated Windows user. Only the owner applies the chosen command in an
administrator PowerShell. The netsh alternative is not user-scoped; do not use
it as a substitute for the scoped PowerShell rule.

```powershell
New-NetFirewallRule -DisplayName "mysite-collector-browser-block" -Direction Outbound -Action Block -Program $browser -Profile Any
Get-NetFirewallRule -DisplayName "mysite-collector-browser-block" | Get-NetFirewallApplicationFilter
# Removal, if needed:
Remove-NetFirewallRule -DisplayName "mysite-collector-browser-block"
```

After applying, return to the normal collector user's shell:

```powershell
uv run --project api --frozen --group xreader python -m api.data.attention.browser_selftest --binary $browser --cache-root $cache
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\doctor.ps1 -QueriesPath $q
```

`contained` requires attested rule, zero Established non-loopback endpoints and
working loopback relay. Rule presence alone is insufficient. Record BP1b and
BP3c results; reject unexpected ACLs rather than broadening exceptions.
Version/path/flag changes invalidate admission. TCP polling cannot prove absence
of short-lived connections, all UDP, or activity of unrelated processes.

### 5. Initialize profiles and log in manually

UNRUN: only after browser gates are admitted:

```powershell
uv run --project api --frozen --group xreader python -m api.data.attention.browser_session --site reddit --label r_acct1 --init-profile --queries $q
uv run --project api --frozen --group xreader python -m api.data.attention.browser_session --site reddit --label r_acct1 --interactive --queries $q
uv run --project api --frozen --group xreader python -m api.data.attention.browser_session --site reddit --label r_acct2 --init-profile --queries $q
uv run --project api --frozen --group xreader python -m api.data.attention.browser_session --site reddit --label r_acct2 --interactive --queries $q
```

The owner types credentials in the browser, never in the terminal. Stop at
login/challenge; do not automate challenge solving. Reddit cookie values are
never harvested. For X, initialize each configured X profile similarly with
`--site x`, then explicitly request owner-interactive harvesting:

```powershell
uv run --project api --frozen --group xreader python -m api.data.attention.twscrape_reader --harvest-cookies x_acct1 --interactive --queries $q
```

### 6. Run bounded owner probes in this order

Each command below is initially a **dry run**. Read its purpose, limits and
`approval_digest`. Re-run that exact command adding `--approve <that digest>`
only when the owner approves its provider requests/browser launches.
Do not reuse another probe's digest. Add `--commit (git rev-parse HEAD)` to
record the running revision.

```powershell
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX1 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX2 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX3 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX4 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX5 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PX6 --queries $q
```

PX1 checks query IDs; PX2 compares candidates; PX3 checks each account; PX4
observes cookie rotation; PX5 compares transports; PX6 checks harvesting.
Enable `x_queryid_mode:"sentinel"` first, inspect evidence, then `"auto"`.
Enable `x_cookie_harvest_enabled:true` only after PX6; optional
`x_cookie_refresh_age_days` controls the age trigger. Suspensions are terminal,
not a reason to repeatedly harvest.

Then capture, review and explicitly publish Reddit grammar:

```powershell
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR2 --mode bootstrap --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.surface_tool surface-propose --section browser
uv run --project api --frozen --group xreader python -m api.scripts.surface_tool --approve-surface browser --surface-path $surface
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR2 --mode verify --surface-path $surface --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR1 --mode bootstrap --surface-path $surface --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.surface_tool surface-propose --section gql_anon
uv run --project api --frozen --group xreader python -m api.scripts.surface_tool --approve-surface gql_anon --surface-path $surface
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR1 --mode verify --surface-path $surface --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR5 --queries $q
uv run --project api --frozen --group xreader python -m api.scripts.probe_owner PR6 --queries $q
```

The probe commands still need their own `--approve` digest; publication is a
separate owner decision. PR1 needs a valid gql_anon draft surface; absence must
refuse, not guess request grammar. PR5 compares admitted route classes; PR6
needs seven completed UTC days of local facts. Archive and cookie-HTTP routes
are not fallback options. If PR1/PR2 fail or captures do not fit, retain
missing-not-zero and use the owner-authorized parser-extension workflow on
real captures; do not pretend unsupported responses are empty results.

### 7. Enable measured optional behavior

Change the private JSON and restart after each change. Enable one B3 switch
at a time: `x_quiet_hours_enabled` (with per-account timezone/start/end),
`x_mixed_traffic_enabled` (with bounded `x_mixed_targets`), `x_variation_enabled`,
`x_adaptive_cooldown_enabled`, then `x_warmup_enabled`.

```powershell
uv run --project api --frozen --group xreader python -m api.data.attention.x_behaviour_report --from 2026-11-07 --to 2026-11-14
```

Use actual completed dates. Compare costs and outcomes; no anti-ban benefit is
claimed. Finally enable `reddit_live_methods:["browser"]`, adding `"gql_anon"`
only after its independent verify gate passes. It remains partial for comments.
Enable `reddit_session_check_enabled:true` only for the separate daily session
check; every browser launch still checks login regardless of that switch.

### 8. Daily checks and status meanings

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\doctor.ps1 -QueriesPath $q -Json
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\doctor.ps1 -QueriesPath $q -Live
uv run --project api --frozen --group xreader python -m api.scripts.attention_daily_report --print
```

Check heartbeat freshness, account capacity/rest, missing reasons, probe age,
quarantine and disk space. Doctor PASS means that check passed; WARN needs
attention; FAIL is a failed prerequisite; UNKNOWN means not measured/readable,
never healthy. Exit codes are 0 all PASS, 1 WARN/UNKNOWN, 2 any FAIL.

| State | Owner response |
|---|---|
| resting / not ready | Wait for rest and previous-UTC-day ready mark; do not reset counters |
| budget_spent | Wait for UTC rollover; do not reset charged reads |
| x_login_required | Refresh/harvest once after manual login; preserve accounting |
| x_account_suspended / locked | Stop using that account; no automatic recovery |
| quarantined / proxy_not_admitted | Diagnose route/exit/feed freshness; never bypass to direct |
| needs_probe / probe_stale | Run the specific approved live verify probe |
| surface_changed / surface_unpublished | Review/publish the section and re-verify |
| containment_residual_unaccepted | Browser blocked; complete firewall/admission steps |
| accepted_residual | Residual was accepted, NOT OS containment; owner's selected route is firewall |
| contained | A19 evidence passed for the exact admitted version; not absolute network proof |
| browser_unadmitted / cdp_pipe_unavailable / profile_policy_unsatisfied | Stop browser use; fix the named gate, never disable sandbox |
| missing / unknown / partial | Preserve that evidence classification; never relabel as zero or complete |

Reddit calendar: old feeds stop 13-11-26; API removal begins 12-01-27; public API
ends March 2027. Gaps between feed cutoff and first live settle cannot be
backfilled by this implementation. Respect provider terms and deletion requests;
do not preserve deleted content as a workaround for unavailable sources.

### 9. Register, restart and rollback

UNRUN: run as the same normal Windows user whose actual SID owns the private
policy. Tasks use Interactive/Limited, never elevated or stored credentials.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\start-collector.ps1 -Doctor -DryRun -QueriesPath $q
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-collector-tasks.ps1 -QueriesPath $q -DoctorTime 07:00
Get-ScheduledTask mysite-collector,mysite-collector-doctor | Select TaskName,State
Start-ScheduledTask mysite-collector
```

Collector starts at logon, restarts three times one minute apart and ignores
duplicate starts. Doctor runs daily at local 07:00. Logged-out collection is
not provided. Locked/disconnected rendering still requires owner probe BP12.
Record the first native run; text-shape tests do not prove Task Scheduler.
The launcher `-Doctor` runs offline: FAIL refuses start with exit 5; WARN/UNKNOWN
are logged without treating pending live evidence as a hard collection blocker.

Before a code update stop the collector, back up private state securely, pull
the approved revision, sync frozen dependencies, run doctor and restart.
Browser updates require fresh admission and profile checks before live use.

**Rollback:** stop writers first (`Stop-ScheduledTask mysite-collector`).
For optional-feature rollback set query IDs to `"off"`, harvest and all five
B3 booleans false, session check false, and `reddit_live_methods:[]`; restart.
For transport rollback follow the B1/B2 sections above and preserve charged
reads/rest/ready marks. Never point pre-B2 code at routed private databases.
For task rollback remove both definitions:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-collector-tasks.ps1 -Remove
```

For firewall rollback the owner runs the removal command from step 4, then
keeps browser-dependent features disabled until fresh containment evidence
exists. Do not remove private account data or reset quarantine as a rollback.

S2 `daily` is the catch-up job: run it daily at **13:00 UTC year-round** (14:00 in Belgium in winter, 15:00 in summer), and at user logon/startup after downtime. It resumes from each source's last stored row. `backfill` uses each registered source start and can be rerun; it may take a long time. S2 daily/backfill share `_locks\history` and write `_last_run_daily.json` / `_last_run_backfill.json`. Exit codes: S2 `0` clean, including an idempotent/no-new-rows pass; `1` nothing written because of a failure or lock; `2` rows written but flagged. Read the matching sidecar under `api\data\cache\perp\`.

**Document-only schedule guidance:** the daily 13:00 UTC job should use a UTC trigger or a timezone-aware trigger. S2 does not register, enable, disable or change any Task Scheduler task. The logon/startup catch-up is also documentation only; the owner must configure it separately. Configure the S1 hourly Task Scheduler trigger to **wake the computer to run this task** so its minute-55 run can execute after sleep.

- **Windows Task Scheduler:** the existing S1 hourly trigger at minute 55 remains unchanged; action **Program/script** = `powershell.exe`; **Add arguments** = `-NoProfile -ExecutionPolicy Bypass -File "<absolute path to durable checkout>\deploy\run-perp-collector.ps1"`; **Start in** = `<absolute path to durable checkout>`. Configure the S2 `daily` trigger separately at 13:00 UTC; do not replace the S1 task with it.
- **Linux:** S1 may use `55 * * * *` for `--job hl-snapshot`. S2 daily may use `0 13 * * *` for `--job daily`; export `SCREENER_CACHE_ROOT` when a non-default root is used. Startup catch-up is a separate local service/cron decision.
- **Roots and dry run:** nonempty `-RepoRoot` overrides configured `RepoRoot`; otherwise the launcher uses the configured root or the repository containing the launcher. Cache-root precedence is nonempty `-CacheRoot`, nonempty configured `CacheRoot`, nonempty inherited `SCREENER_CACHE_ROOT`, then `<effective RepoRoot>\api\data\cache`. Empty or whitespace-only CLI, configured or inherited cache roots fall through. `-DryRun` prints effective roots and the selected command without starting the collector.
- **API root:** `deploy\start-api.ps1` has no `-CacheRoot` option. Its root precedence is nonblank configured `CacheRoot`, then nonblank inherited `SCREENER_CACHE_ROOT`, then `<RepoRoot>\api\data\cache`; whitespace-only roots fall through. `-DryRun` prints the effective `SCREENER_CACHE_ROOT`.
- **Coverage:** `uv run --project api python api/scripts/collect_perp.py --coverage --days 2` prints S1 snapshot coverage; add `--all` for stored S2 series coverage.
- **Clock and collection:** keep the PC clock synced. S1 stamps the snapshot at response receipt. S2 stores fetched funding event instants and daily close/as-of data; its `forward`/`backfill` origin is classified from the 48-hour product cutoff.
- **Guards:** a left-behind guard blocks writes until manually cleared. The collector never removes a guard it did not create. Coverage/sidecar output reports S1 guard state only (`takeover-guard-left`; coverage also shows `run-lock lock=absent guard=present`), not its filesystem path; derive the S1 guard as `<effective Perp root>\_locks\hl-snapshot.lock.takeover`. Stop the S1 task, confirm no collector is active and the corresponding `hl-snapshot.lock` is absent, then remove only that derived guard manually. S2 guards follow the same owner-only procedure for the reported path.

### Moving the perp collector to another machine

The S1 Hyperliquid snapshots are irreplaceable and forward-only; S2 source histories can be re-backfilled, but copying `api\data\cache\perp\` preserves completed progress and avoids a long repeat download. On the old PC, disable its Perp tasks and confirm no run is active (`api\data\cache\perp\_locks\hl-snapshot.lock` and `history.lock` absent). Copy the folder intact to the new PC, then configure the intended tasks there. Never copy a `.lock` or `.lock.takeover` file. If an S1 or history guard is present, confirm no run is active, then remove only that exact file by hand; for S1, derive the guard path from the effective Perp root as `<effective Perp root>\_locks\hl-snapshot.lock.takeover` (coverage/sidecar show only its logical state). Snapshots from two machines can be combined: the reader sorts by `collected_at_utc` and ignores exact duplicate lines.

### Local model confirmations

The production model registry is empty by default. S3 implements confirmation plumbing, not a
real model or a reading for ETH. A suggestion alone never changes hand-over. A model must have
an explicit owner confirmation and a separate approval before its last confirmed reading can
appear at `GET /api/perp/handover`. Withdrawal removes it from hand-over without erasing the
confirmation. Approval and confirmation survive a model-version change, visibly marked as
older-version; the hand-over retains the version that was confirmed.

`GET /api/perp/models` reports model inputs, suggestions, pending/confirmed/rejected state and
history health; it accepts no symbol query. `GET /api/perp/history` returns newest decisions
first. The hand-over is exactly `confirmed`, `no confirmed perp reading`, or `history unreadable`.
The four POST actions under `/api/perp/models/<id>/` are `confirm`, `reject`, `approve`, `withdraw`.
All require an explicit `application/json` body. Confirm/reject carry `reading`, `data_day` and
`model_version`; approval/withdrawal carry `model_version`. Stale pages receive 409 rather than
confirming an obsolete suggestion. CORS is not authentication: prove the owner-only network
boundary before activating these write routes in the live service. Offline walkthroughs use
temporary stores and loopback-only listeners; they do not prove phone/tailnet access.

History defaults to `api\data\local\perp\confirmations.jsonl`, outside the cache, and is
gitignored. The optional `SCREENER_PERP_LOG_PATH` selects its path at call time. Never commit,
combine, regenerate or automatically repair that file. Every read/append holds the same
two-second lock with no stale takeover. A left-behind lock causes 503; stop the API and confirm
no writer is active before inspecting it. Do not remove an active writer's lock.

Read-only history verification from the repository root:

```text
uv run --project api python -m api.data.perp.confirmation_log --verify
```

The command reports status, record count, first bad line, lock result and torn fragments.
It may take/release the inspection lock but never rewrites history bytes. A torn final fragment
is reported and skipped; the next append permanently marks it `!TORN`, never reviving it.
A malformed final line can therefore remove the latest decision from the readable state.
Broken hashes/links or non-increasing sequence numbers make history unreadable, distinct from
an empty history; all decision writes then stop.

**Manual damaged-history recovery (no automatic repair):** stop the API; preserve the original
file by manually renaming it in the same directory to `confirmations.damaged-<UTC date>.jsonl`;
restart with an empty history. Hand-over becomes `no confirmed perp reading`, models are
watched-only, and confirmations and approvals must be repeated. Keep the damaged file intact.
When moving PCs, stop the API, verify and copy the exact history file separately from market
data, never copy an active `.lock`/`.lock.takeover`, and start writers on only one machine.

## Single-checkout consolidation, Telegram DPAPI & DataRoot migration (RFC-005)

Run all serving and background refresh from **one canonical checkout** (`DataRoot` externalized
outside the git checkout, e.g. `%LOCALAPPDATA%\my_site\data` on Windows or `/var/lib/my_site` on
Linux), with **2 core processes** (`mysite-api` with integrated `FreshnessSupervisor`, and
`mysite-web`) + optional `mysite-collector` + optional Pair Trading `mysite-pair-collector` and
manual `mysite-pair-archive`:

1. **Telegram credentials (DPAPI, API & watchdog only):**
   Run `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-telegram-key.ps1 -Prompt`
   to encrypt `<bot_token>` and `<chat_id>` into `%LOCALAPPDATA%\my_site\telegram.dat`.
   Only `start-api.ps1` and `watch-api.ps1` call `Import-TelegramConfig`. `start-web.ps1`,
   `start-collector.ps1`, `deploy.psd1`, and `deploy/pair-trading/*.ps1` never receive Telegram secrets.
   `start-api.ps1` and `start-web.ps1` also clear `PAIR_TRADING_COINGECKO_DEMO_KEY` at startup.
2. **Non-destructive `robocopy` migration (`migrate-data-root.ps1`):**
   Stop all `mysite-*` tasks first (including `mysite-pair-collector`), verify port `8000` has no
   orphan `uvicorn` listener left behind after `Stop-ScheduledTask mysite-api` (`Get-NetTCPConnection -State Listen -LocalPort 8000`),
   preview with `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\migrate-data-root.ps1 -DryRun`,
   then run without `-DryRun`. It rejects `ReparsePoint` symlinks/junctions and preserves all
   originals and timestamps (`/COPY:DAT /DCOPY:T`, critical for `pair_trading/supply/archive`).
   After migration, re-point both `mysite-pair-collector` (`register-collector-task.ps1 -RepoRoot <canonical> -CacheRoot <DataRoot>\cache`)
   and `mysite-pair-archive` (`register-archive-task.ps1 -RepoRoot <canonical> -CacheRoot <DataRoot>\cache`).
3. **Consolidated Task Scheduler registration:**
   Run `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-tasks.ps1 [-IncludeCollector] [-IncludeWatchdog]`.
   This registers `mysite-api` and `mysite-web` (plus optional `mysite-collector` and `mysite-watch-api`),
   unregisters retired standalone tasks (`mysite-htf-refresh`, `mysite-perp-collector`, `mysite-route-feeder`),
   and retires `%LOCALAPPDATA%\my_site\perp-site\`. `mysite-pair-archive` stays manual via
   `deploy\pair-trading\register-archive-task.ps1`.
4. **Dead-API OS watchdog (`watch-api.ps1`):**
   Runs `api/scripts/probe_api_health.py`, escalates `api_unreachable` inside Python via
   `TelegramNotifier`, and restarts `mysite-api` at the third failed check in a row (about 6 minutes),
   never within 5 minutes of the last restart it asked for.
5. **The Linux server:** section "Linux server" below.


## PC attention refresh

No GitHub workflow collects data (owner decision 2026-12-07): the six former data workflows were removed and
`api/tests/tooling_guards/test_no_github_data_jobs.py` keeps only `ci.yml`, unscheduled and unable to commit. The
snapshot jobs (narrative, pairs/OHLCV, FRED liquidity, chain growth, LiqTide) run inside the API's freshness supervisor;
the attention store is refreshed by this task:

- `deploy\run-attention-refresh.ps1` runs `api/scripts/refresh_attention.py` in order: default, `categories` (both
  fatal), `xsearch`, `exchange_volume`, `hyperliquid_volume`, `trends`, `classify,resolve_wiki,resolve_trends,company_pages` (this
  one and `trends` with `--with pytrends==4.9.2`), `reddit` (all non-fatal). Then `api/scripts/attention_extra.py` verifies the
  step logs (fatal: a code error, a missing result line or a stale Wikipedia/CoinGecko store makes the task exit
  non-zero) and `record_probe` records only the sources it passed, into `<DataRoot>\attention\probe_records.json`
  (seeded from the tracked `api\data\attention\probe_records.json`, which is never written on the PC). Step logs are in
  `%LOCALAPPDATA%\my_site\logs\attention-refresh-steps\`. Every call uses `--frozen`; it sets
  `SCREENER_DATA_ROOT`/`SCREENER_CACHE_ROOT` exactly like `start-api.ps1` and never runs git. `-DryRun` prints the steps.
- When a fatal step or the verifier fails, the launcher sends one urgent Telegram alert (`attention_refresh_failed`)
  through `Send-DeployAlert`, deduplicated and repeated at most daily; the next clean run resolves it. With the
  Reddit/X owner switch on but `attention_keys.dat` missing or unreadable (Reddit keys, or the X token while
  `ATTENTION_X_LIVE=1`), it sends `attention_social_keys_missing` instead of skipping silently; loaded keys resolve it.
- A step exit `2` from `refresh_attention.py` means "no series is `ok` yet", not a failure. On 2026-12-07
  `hyperliquid_volume` exited 2 because every stored Hyperliquid series had 3–49 days (fewer than the 90 that `ok`
  needs) while rows were still written through 2026-12-06. The verifier counts written rows as refreshed, so this
  stays non-fatal and goes away once the series reach 90 days.
- `deploy\register-attention-refresh-task.ps1` registers `mysite-attention-refresh`: daily 07:40 local time,
  current user, Interactive, Limited, `IgnoreNew`, `StartWhenAvailable`. `-Unregister` removes it; `-DryRun` prints.
  The task re-reads the launcher file every run, so launcher changes need no re-registration.
- `pytrends==4.9.2` is an api dependency, so the in-process /narrative snapshot (`narrative_proxies`) gets its
  pytrends part on the PC.
- Slice B adds three non-fatal, `--frozen` steps immediately after `onboarding` in order: `venue_lists` (refreshes
  Binance, Bybit, and Hyperliquid tradeable venue lists), `enrichment` (prepares markets, DefiLlama slug, contracts,
  and repos for watching coins and unverified members), and `pit` (writes the daily first-write-wins point-in-time
  universe parquet). `PAIR_TRADING_COINGECKO_DEMO_KEY` is captured and cleared from the task process environment before
  any step runs, passed exclusively to `enrichment` via `StepEnv`, removed in `finally`, and never printed (`-DryRun`
  prints only `Demo key variable = set|not set`).

### Reddit and X: off until the owner turns them on

The Reddit and X steps are **disabled by default** and every run logs `attention refresh step reddit: skipped:
disabled by owner` (same for `xsearch`). The switch is the existing creator pause of the `mysite_collector` system
("X & Reddit Social Collector", `api\data\dataset_registry.py`), read by `api\scripts\social_gate.py`. Stored keys never
turn the steps on. To enable them:

1. Store the keys (hidden prompts, DPAPI, `%LOCALAPPDATA%\my_site\attention_keys.dat`):
   `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-attention-keys.ps1 -Source reddit` and/or
   `... set-attention-keys.ps1 -Source x`; check with `... -Status`. Only this launcher reads the file, and each key is
   set only for its own step.
2. Turn the switch on: in `<DataRoot>\state\system_toggles.json` set `"mysite_collector": true` (keep the other
   entries). This is the same switch `/system` shows for the social collector.
   **This also lets the X & Reddit social collector run.** The `mysite-collector` task (registered on this PC, at
   logon) starts `python -m api.data.attention_collector`, which checks this switch once at start: while it is off it
   logs `status=paused` and exits; once it is on, the next start (next logon or `Start-ScheduledTask
   mysite-collector`) runs the collector until stopped. Turning the switch off again does not stop a collector that is
   already running: also run `Stop-ScheduledTask mysite-collector`. To use only the daily Reddit/X refresh steps, keep
   the collector off with `Disable-ScheduledTask mysite-collector` before turning the switch on.
3. X also needs the user environment variable `ATTENTION_X_LIVE=1` (`[Environment]::SetEnvironmentVariable(
   'ATTENTION_X_LIVE', '1', 'User')`); without it the X step logs `skipped: X not live`.

To turn them off again: set `"mysite_collector": false` (or remove the entry) or add `mysite_collector` to
`SCREENER_DISABLED_SYSTEMS`; `set-attention-keys.ps1 -Remove` deletes the keys.

Owner steps: `uv sync --project api --frozen --group xreader` (a plain sync would remove the `xreader` group);
`powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-attention-refresh-task.ps1`;
`Start-ScheduledTask mysite-attention-refresh`; check that `<DataRoot>\cache\attention\onboarding\ledger.json` has a
new modified time. Rollback: `register-attention-refresh-task.ps1 -Unregister` (the data stays, just fresher).

## GitHub jobs that do not see approved placements

None: since 2026-12-07 no GitHub job reads narrative, keyword or article files for data collection. Every consumer of
the approved placements (`<DataRoot>\llm_onboarding\approved\`) runs on the PC.

## Narrative bot (LLM narrative onboarding)

A free Cloudflare Workers AI model drafts a narrative placement, Trends name and Wikipedia title for each coin that
turns `member`; software checks the draft and the owner approves or rejects it in Telegram. Approved choices go to
`<DataRoot>\llm_onboarding\approved\` (never the repo); the site picks them up on the next request. Nothing happens
while `api\data\llm_onboarding.json` says `"mode": "off"`. The shipped mode is `"live"` (owner decision 2026-12-07); to turn
it off set `"mode": "off"` (or `"shadow"`) in that file (a PR or a local edit the auto-pull keeps).

- `deploy\set-llm-keys.ps1` stores the Cloudflare Account ID and Workers AI token (hidden prompts) in
  `%LOCALAPPDATA%\my_site\llm_keys.dat` (DPAPI, this user on this PC). `-Status` shows what is set; `-Remove` deletes.
- `deploy\start-narrative-bot.ps1` loads `telegram.dat` and `llm_keys.dat` into its own process only, sets the same
  data roots as the API and `SCREENER_NARRATIVE_BOT=1`, then runs `api.data.attention.llm_onboarding_bot`. `-DryRun`
  prints what it would do. No other launcher reads `llm_keys.dat`.
- `deploy\register-narrative-bot-task.ps1` registers `mysite-narrative-bot`: at logon, current user, Interactive,
  Limited, 3 restarts, no time limit, `IgnoreNew`. `-Unregister` removes it; `-DryRun` prints.

Owner runbook (shadow first):
1. `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\set-llm-keys.ps1`, then `... set-llm-keys.ps1 -Status`.
2. Set `"mode": "shadow"` in `api\data\llm_onboarding.json` (a PR or a local edit the auto-pull keeps).
3. `powershell -NoProfile -ExecutionPolicy Bypass -File deploy\register-narrative-bot-task.ps1`, then
   `Start-ScheduledTask mysite-narrative-bot`. `/system` shows "Narrative Onboarding Telegram Bot" running.
4. Approve one definition, then one coin (recorded as SHADOW, nothing changes on the site), and try Reject (picker).
5. Switch to `"mode": "live"` and approve one coin; check `approved\*.json`, Discovery and /narrative, and that
   `git status` stays clean.

Telegram replies: `status`, `pause`, `resume`, `requeue <SYMBOL>`, `requeue def:<narrative-id>`. Rollback: set
`"mode": "off"` or send `pause`; `Disable-ScheduledTask mysite-narrative-bot`; to undo placements rename
`<DataRoot>\llm_onboarding\approved\` (owner files are never touched). If Workers AI answers 429/4006 the bot stops
for the day and alerts; a 409 alert means a second poller uses the bot token.

## Research worker

Heavy calculations run in a process of their own at low priority, so that the site stays fast. The worker reads the research
lake, writes only its answers, uses no key and asks nothing from the internet.

- `deploy\start-research-worker.ps1` sets the same data roots as `start-api.ps1` and runs
  `python -m api.scripts.research_worker run`. `-DryRun` prints what it would do.
- `deploy\register-research-worker-task.ps1` registers `mysite-research-worker`: at logon, current user, Limited, 3 restarts,
  no time limit, `IgnoreNew`. `-Unregister` removes it; `-DryRun` prints.
- It takes no job until `mysite_research_worker` is on in `<DataRoot>\state\system_toggles.json`.

Check, with `SCREENER_DATA_ROOT` and `SCREENER_CACHE_ROOT` set as the launcher sets them:
`python -m api.scripts.research_worker enqueue canary_selftest`, and a minute later `... research_worker status`.
On Linux: `deploy/systemd/mysite-research-worker.service`.

**The ledger of the tests.** A replay on real prices runs only for a try that was registered before anybody saw a result, and every look is counted,
also one that failed. `register <file.json>` writes a campaign: `name`, `hypothesis`, `stage`, `human_prior_cutoff`, `carried_from` and `tries`, each
with `name`, `role` (`candidate` once, `registered`, `explains`, `robustness`) and `spec`. Then `enqueue backtest_run --campaign <name> --spec <file>`
per try. `enqueue validation_run --campaign <name>` calculates the proof, once: after it the campaign is closed. `ledger` walks the whole ledger. Nothing in it can be changed or taken out; what a try of role `explains` found stays closed until the decision
of its campaign is written. The ledger is in `state/research/experiments.sqlite3`, and so in the backup.

## Linux server

The programs as systemd units: `deploy/systemd/` (rules: ops spec (c4) and (d), guard `api/tests/deploy/test_systemd_units_guard.py`).
The Windows PC stays the real site until the move. Updates, watch, backup, firewall and the daily attention tasks come in later pieces (S2 to S7).

| Unit | What | Enabled |
|---|---|---|
| `mysite-api`, `mysite-web` | The site, on the Tailscale address only | yes |
| `mysite-pair-collector`, `mysite-pair-archive.timer` | Pair Trading | yes |
| `mysite-narrative-bot` | Telegram bot | yes, never while the PC runs one too |
| `mysite-research-worker` | Heavy calculations; no network, no key | yes; it takes no job until its switch is on |
| `mysite-collector` | X and Reddit | **no**, paused by the owner |

Three commands, all with `sudo /usr/bin/python3` (piece S4). They need nothing that must be installed first:

| Command | What |
|---|---|
| `/opt/my_site/deploy/linux/install.py` | Shows what it would do: users, folders, units, rights, firewall. With `--apply` it does it. A second run changes nothing |
| `... install.py --keep-firewall` | In a **new** connection, within five minutes. Without it the firewall is taken back by itself |
| `/opt/my_site/deploy/linux/preflight.py` | Looks at the whole machine, changes nothing, says per fault how to repair it. `--json` for a program |

Two programs run by themselves, once `install.py --apply` has seen the libraries and the pages:

- **`mysite-sync-main`**, every 15 minutes: goes to the newest commit of `main` of which every check on GitHub is green, installs libraries, builds the
  pages beside the old ones, and restarts what is switched on. When new pages do not answer, the old ones come back. A failed step waits 15 minutes,
  1 hour, 4 hours, then a day. The first run makes the libraries and the pages: `sudo systemctl start mysite-sync-main`. Read it with
  `journalctl -u mysite-sync-main -n 50`. It needs `uv` and `pnpm` in `/usr/local/bin` and Node 22 in `/usr/bin`.
- **`mysite-watch`**, every 2 minutes: looks at the API, the pages and the collector, restarts only what is down (the API at the third look), and tells you
  by Telegram. It reads the site's database and never writes in it.

Users, folders, rights and key files stand in one table, `deploy/linux/layout.py`. As long as `/etc/my_site/trial.env` exists, the server fetches nothing.
Remove it at the move and restart `mysite-api`. The CI job `linux-install` runs all of this for real, with planted mistakes.

Rules for the build of the libraries and the pages, each proven by a real run on 28-12-26:

- **Python outside a home folder:** `UV_PYTHON_INSTALL_DIR=/opt/mysite-python` before every `uv sync`. The units cannot see `/home` or `/root`.
- **DuckDB's extensions too:** `SCREENER_DUCKDB_EXTENSIONS=/opt/mysite-duckdb` before `python -m api.scripts.install_duckdb_extensions`, readable by all.
- **The queue file first:** `install -o mysite -g mysite-research -m 0660 /dev/null /var/lib/my_site/state/research/experiments.sqlite3`. When the API
  makes it by itself, the worker (another user) may not write it and stops with `attempt to write a readonly database`.
- **The lake:** the worker can read it only while the API has it open. Until that is solved (before Step 5) `lake_probe` can fail; the other jobs do not read it.
- **Git:** `git config --system --add safe.directory /opt/my_site`, else the archive job notes no version.
- **The address:** `/etc/systemd/system/mysite-api.service.d/10-host.conf` and the same for `mysite-web`, with
  `[Service]`, `Environment=MYSITE_TS_IP=<tailscale address>` and for the API `Environment=SCREENER_CORS_ORIGINS=http://<tailscale address>:3000`.
  Without it nothing starts and nothing listens.
- **Keys:** one file per program in `/etc/my_site/`, `root:root 0600`, outside the repo. `api.env`: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
  `LSE_API_KEY`, `FRED_API_KEY`. The names of the other files stand in the units; `web.env` and `research-worker.env` hold no key.
- **The salt of the Narrative voices:** `/var/lib/my_site/attention/voice-salt`, `mysite:mysite 0640` (the backup must be able to read it). It hides the names of people who post; on the PC it is
  `~/.screener-reddit-salt`. Keep the same one: with another the count of different people begins anew, so the
  server never makes one by itself.

Daily use:

| To do | Command |
|---|---|
| Is everything running? | `systemctl list-units 'mysite-*'` |
| Read what a program says | `journalctl -u mysite-api -n 100` |
| Restart one | `sudo systemctl restart mysite-api` |
| Stop everything | `sudo systemctl stop 'mysite-*'` |
| Turn the heavy calculations on or off | edit `/var/lib/my_site/state/system_toggles.json`, then `sudo /usr/bin/python3 /opt/my_site/deploy/linux/install.py --apply` (an editor may make a new file with other rights) and `sudo systemctl restart mysite-research-worker`: it reads the file as it was at its start |

### Solana, every night

`mysite-solana.timer` counts the last finished day of Solana at 01:05 UTC: 170 MB and 10 to 27 minutes, in the slice that gives way to the site.
It does nothing until the owner turns `onchain_solana` on in `/var/lib/my_site/state/system_toggles.json`.

- **Keys** (`/etc/my_site/onchain.env`: `SOLANA_PINAX_KEY`, `SOLANA_MARKET_KEY`): on the PC `deploy\pc\send-keys.ps1 -Server <you>@<server> -Solana`, then the
  command it names on the server.
- **What the last run did**, and the blocks used this month per provider: `/var/lib/my_site/cache/onchain/solana/run.json`, and `journalctl -u mysite-solana`.
- **It stopped because the two providers disagree:** look at it first. To go on: `sudo -u mysite env SCREENER_DATA_ROOT=/var/lib/my_site SCREENER_CACHE_ROOT=/var/lib/my_site/cache
  /opt/my_site/api/.venv/bin/python -m api.scripts.snapshot_solana_activity --resume`, from `/opt/my_site`.
- **Off:** set the switch to `false`. The stored days stay on the page.

## Stream keys

Keyed narrative collectors (`github_dev`, `youtube_channels`, `farcaster`, `tiktok_rotated`) run inside the nightly
`deploy\run-attention-voices.ps1` pass after `telegram_channels` and `news_gov`. Each step is off by default until
its key is stored, its `sources.json` row is approved, and its switch in `<DataRoot>\state\system_toggles.json` is on.

- `deploy\set-stream-keys.ps1 -Source github|youtube|neynar|monid` stores each key (hidden prompt, DPAPI) in
  `%LOCALAPPDATA%\my_site\stream_keys.dat` outside the repo. `-Status` prints which keys are present (never values);
  `-Remove` deletes the file.
- Only `deploy\run-attention-voices.ps1` reads `stream_keys.dat` via `Import-StreamKeys`, setting only the environment
  variable (`NARRATIVE_GITHUB_TOKEN`, `NARRATIVE_YOUTUBE_KEY`, `NARRATIVE_NEYNAR_KEY`, `NARRATIVE_MONID_KEY`) for the
  single step being run and clearing it immediately afterwards.
- Switches: `attention_github_dev`, `attention_youtube_channels`, `attention_farcaster`, `attention_tiktok_rotated`.
  YouTube and Farcaster also wait until their curated channel lists meet the switch-on bar (20 and 10 channels).

## Smaller Screener downloads

The Screener asks 200 (daily: 500) bars per coin and timeframe each time; normally only 2 of them can be new. The user
environment variable `SCREENER_SMALL_TAIL` of the API decides what it asks. It is read when the API starts.

| Value | What happens |
|---|---|
| not set, or `off` | as always |
| `compare` | the pages work as always; beside it the small way (about 26 bars) fills `<cache>\ohlcv_tail\`, and every closed bar of both is compared |
| `on` | the pages use the small way; the whole window is still asked once a day, and whenever anything about a small batch is not right |

1. `[Environment]::SetEnvironmentVariable('SCREENER_SMALL_TAIL', 'compare', 'User')`, then restart the API.
2. After 48 hours, with the data roots set as the launcher sets them: `python -m api.scripts.small_tail_report`. It ends with 0
   only when every compared bar was equal and no older bar was changed by the source.
3. Only then the value `on`, and restart the API. Back at any time: the value `off`, and restart the API.
