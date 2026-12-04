---
name: spec:justowling-htf-cycle-score
description: "Executable independent sixteen-input HTF evidence-score contract"
date: 26-11-26
metadata:
  node_type: memory
  type: spec
  feature: cycle-regime
---

# Justowling HTF bottom evidence — calculation contract

**Scope:** owner-selected `independent_free` and `reported_local_windows` contracts, 2026-11-26. Not a BitcoinBottom replica. Source bindings, permissions, daily indexing, observed schemas, historical gaps and verification: `justowling-htf-sources_REF_26-11-26.md`. ETF data means the publisher-reported, revisable BTC-flow aggregate—not a certified complete/final all-fund total.

## Product contract

- Source ID: `justowling_htf_bottom_evidence`; algorithm ID: `justowling-htf-bottom-evidence-v1`.
- One optional aggregate numeric **score**, scale 0–100; not a probability or confidence. Higher means more relative bottom-like evidence under the declared heuristic. No performance, top, return, buy/sell, allocation or mining-profitability claim.
- Semantically HTF. Daily sample date, collection time, per-input measurement dates and macro/ETF lags remain visible and distinct from the horizon. Generic cadence mapping remains unchanged.
- Placement amendment: **Bitcoin Context**, `/bitcoin-context`, subtitle HTF evidence. Full factors/history/provenance stay off the homepage; the direction instrument gets only its optional HTF source and a detail link. Technical structure exposes weekly and monthly period ends separately; its canonical component date/lag use the oldest required end, not a concealed newer weekly date alone.
- No owner direction configuration, thresholds, confirmations, readings or installed market model is created. The owner's optional numeric-to-direction mapping remains explicit, pending and separately confirmed under D34.
- Preserve all 16 source concepts and their published relative weights. The prior proposed 9-input/four-family 30/25/30/15 model is superseded; it was neither source-faithful nor empirically justified. Reusing published weights here is a declared design choice, not a claim of inherited backtest validity or independent evidence.
- Component rows are explanations of one source, never separately countable direction confirmations.

## Notation, clocks and primitives

`D` is a completed UTC crypto data day. CM `P[D]` is the fixing at midnight starting D+1, labelled by D, not an intraday/venue close. Bitview level values use the final block assigned to D under its monotonic block timestamp clock. Do not combine values from different crypto days.

- `mean_n(x)[D]`: arithmetic mean of exactly n consecutive daily observations ending at D, including D. Missing member → unavailable; no interpolation, shortening, zero-fill or skip-na mean.
- `delta(C)[D] = C[D] − C[D−1]` for compatible same-version cumulative series. Negative flow from a supposedly cumulative nonnegative quantity → invalid/inconsistent input, not clamped zero. Empty block days are not manufactured from forward-resolved boundaries.
- EMA_n: seed at the nth consecutive close with the arithmetic mean of the first n closes; subsequent `EMA = (2/(n+1))×close + (1−2/(n+1))×previous`. Reset continuity after a gap and require a new complete seed. Use existing indicator facilities only if they implement this exact contract; do not alter unrelated indicators silently.
- Weekly closes: UTC Monday–Sunday, all seven daily fixings present, final Sunday fixing. Monthly closes: complete UTC calendar month, every daily fixing present. Require the **latest expected closed period** ending at/before D; if that new period is incomplete/invalid, an older valid feature is display-only, not a current substitute. Carry a valid closed-period feature only while no newer period is expected to have closed.
- RSI(14): call the existing Python `compute_rsi` separately on **contiguous complete weekly/monthly segments**, requiring 15 consecutive closes for 14 changes. Never drop missing periods and stitch remaining bars together: the shared RMA does not itself reset at internal NaNs. Its pinned SMA-seeded Wilder convention is first 14 changes then alpha 1/14. All-gain →100, all-loss →0, both averages zero →undefined/unavailable, not silently 50. No global RSI change.
- ATH: running maximum of **complete CM daily history from the fixed origin 2010-07-18 through D**. Only a strictly greater close resets its date; an equal close does not reset age. Any missing daily close in that origin-to-D history invalidates ATH/drawdown/age until repaired from the source; a short local cache cannot redefine the origin. No skip-na maxima or future peak dates.
- Halving dates: actual mainnet blocks at multiples of 210000. Four observed timestamps are recorded in the source REF. Use their UTC dates, not US-local labels or a guessed future halving date.

Every reconstructed daily score has evaluation instant `T(D) = 12:30:00 UTC on D+1`; historical freshness is evaluated against T(D), never the wall clock of a backfill. A later live refresh uses its real cut instant and records it. Raw crypto bars still end at D; source/release evidence must be available at the relevant cut.

Use pinned `exchange_calendars==4.13.3` XNYS sessions/actual scheduled closes for ETF windows, half-days and exceptional closures; include its version in the spec/source fingerprint. The build installed this pin and its required transitive dependencies without upgrading unrelated packages. Existing LSE calendar consumers are unchanged; OFR publication business days remain a separate declared model, not XNYS release days.

### Normalizer R: point-in-time empirical rank

For daily factor x at D, fix the expected daily positions in `[D−1460 days, D)` before inspecting values; retain positions on/after the factor's mathematical/source eligibility date, not merely its first fetched/surviving row. Require at least **365** prior valid values and 90% of those expected positions. Weekly/monthly/session references below use their explicit calendars analogously. A missing value never extends the window backward or moves its eligibility origin forward. Recent required raw windows must themselves be complete unless an explicit component rule states otherwise. No current or future observation enters the reference sample.

`p = (count(x_i < x_D) + 0.5×count(x_i == x_D)) / n`.

- Higher-raw-is-bottom-like: `R↑(x)=2p−1`.
- Lower-raw-is-bottom-like: `R↓(x)=1−2p`.
- Exact ties use the parsed finite numeric values. A constant reference/current series gives 0. An observation beyond the reference range gives ±1. No distribution fit, outlier deletion or probability calibration.
- Weekly features: earlier closed weekly observations within 208 weeks, minimum 52 prior observations, same 90% coverage rule. Monthly: 48 months/minimum 12. Do not count a carried weekly/monthly value as seven/thirty independent observations.
- ETF factors deliberately use the complete local-window transforms below, **not R**. The owner selected this after the free source's twelve historical session holes were measured. No ranking of incomplete historic windows, zero-filling, silent fund-total reconstruction or reduction of the sixteen-concept inventory.
- Source corrections may change retrospective ranks. Only locally archived as-received snapshots support as-published replay. Reconstructed history is labelled revised-history, not a leakage-free trading backtest.

## Sixteen component definitions

| ID | Weight | Executable independent raw measure and transform |
|---|---:|---|
| `mvrv` | 0.93 | Bitview `mvrv/day1`, provider-native creation-block oracle accounting. `R↓(mvrv)`. Not ETF-adjusted MVRV. |
| `puell` | 0.70 | Bitview `puell_multiple/day1`: its documented trailing-block-window subsidy-value ratio, excluding fees. `R↓(puell)`. Do not relabel it a calendar-day issuance/revenue ratio. |
| `realized_loss_pressure` | 0.70 | Define daily USD loss L as delta of `realized_loss_cumulative`; realized cap C from `realized_cap`. Denominator A[D] = sum of `max(C[j]−C[j−1],0)` over the 365 days ending D. Require A>0 and every member. Intensity I[D] = `10000×mean_7(L)[D]/A[D]`. Raw X[D] = max over **all 30 consecutive valid I values**, j=0..29, of `I[D−j]×(1−j/30)`; missing/undefined member →unavailable. `R↑(X)`. This is positive-realized-cap-change-normalized pressure, NOT measured external inflow or BitcoinBottom's undisclosed 60bps event formula. |
| `lth_loss_share_150d` | 0.40 | Bitview `lth_supply_in_loss_share/day1`, percent of **150-day LTH supply** underwater; `R↑(value)`. Preserve 150d in visible explanation, not 155d. |
| `reserve_risk` | 0.20 | Bitview positive `reserve_risk/day1`, spot/HODL bank; `R↓(value)`. Null/zero bank remains unavailable; do not substitute an MVRV-based stand-in. |
| `supply_loss_share` | 0.93 | Bitview `supply_in_loss_share/day1`, BTC-weighted percent of total cohort supply underwater; `R↑(value)`. Not UTXO-count loss percentage. |
| `mining_pressure_proxy` | 0.70 | Daily claimed subsidy B and fees F from cumulative differences; difficulty Q from Bitview; CM P. Raw X[D] = `P[D]×mean_90(B+F)[D] / mean_90(Q)[D]^0.45`. Require positive difficulty/denominator. `R↓(X)`. A difficulty/revenue-pressure proxy, NOT USD production cost or a statement that miners are underwater. Any positive fitted cost/unit constant would cancel from rank comparisons, so none is invented. |
| `technical_structure` | 0.85 | `0.35×R↓(weekly RSI14) + 0.15×R↓(monthly RSI14) + 0.50×R↓(P_week/EMA200_week)`, using the weekly/monthly normalizers above and only completed periods. All three required. No adaptive previous-bottom thresholds or bull-peak fitting. |
| `etf_flow_proxy` | 0.40 | f[s] is BGeometrics' reported BTC net-flow aggregate for session s; estimate USD flow G[s]=f[s]×CM P[s]. Require **136 consecutive expected XNYS sessions**: latest 10 are the target, immediately preceding 126 the baseline. Let M=mean of the latest 10 G values and A=mean absolute G over the preceding 126. Component=`−tanh(M/A)` if A>0; if A=0 and M=0 contribute explicit 0; if A=0 and M≠0, unavailable. No fitted scale. Display “reported BTC-flow proxy; estimated USD; revisable”, never certified reported-dollar cash flow. |
| `etf_flow_price_proxy` | 0.65 | Over exactly 126 complete XNYS sessions ending s, q=max(f,0) and E=sum(q×P)/sum(q), requiring positive denominator and finite positive E/P. Component=`(E−P[s])/(E+P[s])`, bounded strictly between −1 and +1 for positive prices, neutral at equality. No historical percentile warmup. This is a recent positive-net-flow-weighted price proxy, NOT actual investor cost basis, holdings, AUM or signed-inventory P&L; redemptions cannot create negative inventory/cost denominators. |
| `pi_ratio` | 0.70 | CM daily `EMA150(P)/(0.745×SMA471(P))`; `R↓(ratio)`. Complete seeds/windows required; no cross-only event or future bottom labels. |
| `previous_halving_high` | 0.50 | H = maximum CM fixing over every expected daily position in the completed halving epoch immediately preceding the current one; require a complete epoch except the declared CM-origin truncation for the pre-first-halving epoch. Freeze H when the actual halving occurs; the whole halving UTC day belongs to the new epoch and evaluation is after its fixing. Historical X[t]=P[t]/H[t] uses the H frozen for **that historical epoch**, never today's H. First require valid H and R's warmup; include all valid historical X values, even X>1.3, in the rank reference. Then if current X>1.3 contribute explicit 0 (“outside prior-high context”); otherwise use `R↓(X)`. No usable prior epoch/history →unavailable, not zero. A previous-halving-epoch-high proxy, not a hindsight bull-market top. |
| `closing_drawdown` | 0.40 | `P[D]/ATH[D]−1`; `R↓(value)`. This is current closing-price drawdown, NOT intraday deepest trough retained until a later ATH. CM does not provide intraday lows here. |
| `financial_stress_ofr` | 0.40 | Define X[u] over the date interval from the 126th XNYS session at/before u through u. Require an OFR observation for **each of those 126 expected sessions**; include any additional actual OFR holiday-dated observations in that interval in the maximum too. X[u] is the maximum aggregate FSI there. Rank X[u] against X evaluated at the previous **504 expected XNYS session dates** before u, minimum 252 valid peaks and 90% expected-position coverage; `2p−1`. Never extend the interval to obtain 504 surviving peaks. This XNYS measurement-window convention does not claim OFR publishes/releases on the XNYS calendar. Carry the latest actually/nominally available dated observation as defined below. Not NFCI. |
| `ath_age` | 0.50 | Calendar days since the running ATH close under the strict-new-high tie rule; `R↑(days)`. No fitted 420-day curve or future top date. |
| `halving_calendar_prior` | 0.20 | Let z=clamp(days since latest actual halving /1458,0,1). Piecewise-linear component through `(0,−1),(0.45,−1),(0.60,+1),(0.75,+1),(0.90,−1),(1,−1)`. No wrap/reset until an actual next halving. A declared calendar heuristic, not measured market evidence or a prediction that cycles repeat. |

### Required numeric boundary rules

All raw floating values must be finite. Prices, positive valuation ratios, difficulty and denominators must be positive; supply loss shares must lie in 0–100. Daily realized losses, subsidy and fees must be nonnegative. Invalid values are typed invalid/unavailable, never clipped into plausible observations. Percentile scores are bounded by construction; aggregate only eligible finite components. Preserve raw precision for calculations; UI rounds score to one decimal, not intermediate components.

An actually reported zero flow is valid; an absent expected session is not zero. Completeness here means every required **reported aggregate session value** exists—not that fund membership or issuer finality is independently certified. Preserve the constant qualification `reported/revisable; fund completeness unverified`; a known partial/error flag, malformed row or missing date makes the affected window unavailable. A zero positive-flow sum makes the price proxy unavailable. Use same-session CM fixing P[s], not today's price substituted into historical flows. No per-fund reconstruction or invented fund-inception dates.

## Aggregate, applicability and missingness

Published weights total **9.16**. When all sixteen apply and are valid:

`c = sum(w_i×s_i)/9.16`; `score = 50×(c+1)`.

No sigmoid, fitted calibration factor, intercept, probability interpretation or trading/action threshold.

ETF factors are **structurally not applicable before 2024-01-11**. Before that date, the defined historical membership is fourteen factors with denominator **8.11**. From launch onward, ETF warmup/missingness is insufficient/unavailable, not “not applicable”. History must expose the applicability profile and denominator so fourteen-input and sixteen-input periods are never silently presented as the same coverage.

For each date, require every applicable component and its warmup. Any missing, stale, invalid or insufficient applicable component makes the aggregate unavailable; do not dynamically reweight around outages. Retain component reasons, expected/available weight and last valid dated aggregate for display only. No fallback from full to partial aggregate, no “missing equals neutral”.

A full aggregate may start later than the source price history because EMA/rank/halving/ETF warmups differ. Do not promise a 2015/2018/2022 complete-16 replay: ETFs did not exist and the new model's availability is computed, not invented. Those periods may still support individual-factor and explicitly fourteen-factor descriptive review where actually eligible. Any lack of eligible full historical data is shown, never repaired using future observations or today's denominators.

## Freshness, alignment and correction policy

- Daily job target: 12:30 UTC, no request-triggered provider calls. A failed run does not refresh `observed_at` or redate old data. Exact production task creation is separately authorized.
- D is the latest **common completed UTC day** available for CM and all selected Bitview crypto metrics, excluding the UTC day containing the evaluation cut. If D is older than `UTC_date(cut)−2 days`, aggregate is stale, not current. Use the historical cut for reconstructed scores, not the backfill machine's wall clock. This is an explicit operational tolerance, not a provider SLA.
- Bitview day boundaries must advance and final D height must be computed and at least six blocks behind tip. Require compatible metadata/generations **within each series/window** and stable per-series versions before/after collection; different series normally have different version numbers and must not be required equal. Incomplete computation or a changed in-flight series version makes that run unavailable. Do not silently retry a changing algorithm into another interpretation.
- ETF cut: choose the latest reported session s≤D already seen by the evaluation cut; require the complete 136/126 expected XNYS-session windows ending at s, never the last 136/126 non-null rows. For revised-history availability and a conservative expected floor, model a session's publication at **one minute after the next XNYS session's actual scheduled close**, including early closes/DST. This is a declared lag assumption, not a provider SLA/finality claim. Let U be the latest session at/before D whose modeled time passed; require s≥the second XNYS predecessor of U, otherwise stale. Forward/as-received eligibility uses actual first-seen time. No expected U →insufficient. Retain date/lag and the reported/revisable qualification; do not label the aggregate a verified complete all-fund total.
- OFR's documented lag is two business days, with no exact publication hour/calendar established. For revised-history replay, model observation u as available at 00:00 UTC on the third date strictly after u that is Monday–Friday and not a holiday under the pinned pandas USFederalHolidayCalendar; this adds a conservative day, not a claimed OFR timestamp. Let U be the latest XNYS date at/before D whose modeled availability is ≤cut. Select u only if u≤D and its actual first-seen time (forward replay) or modeled availability (reconstruction) is ≤cut. Require `u ≥ the second XNYS predecessor of U`; older means stale. Compare u by date, so real OFR observations on non-XNYS holidays can qualify. No expected U →insufficient. Retain extra holiday rows: the measured file has 46 extra OFR dates and two missing XNYS dates. Required peak-window holes remain unavailable, not zero stress.
- Source period, `data_day`, retrieval time, first-seen time, algorithm/series metadata version, payload hash and correction provenance are distinct fields. Old stored history/confirmations are immutable. A new correction creates a new evidence generation; it does not rewrite what the owner previously saw or confirmed.
- Once retained snapshots exist, as-received replay uses only releases actually seen by the simulated cut. Older vendor history without vintages is marked revised-history with the explicit modeled availability convention, not certified point-in-time. Store `availability_basis=first_seen` or `modeled_lag` per input. Weights selected in 2026 cannot be called out-of-sample for earlier cycles.
- New upstream method/version/metadata changes bind into source version and token. A new day's value or corrected evidence invalidates the old observation token; a methodology change also invalidates old source-version confirmations. No owner reading is automatically renewed.
- Separate semantic identity from transport audit metadata. Confirmation tokens bind the spec, used values/history/reference windows, measurement dates, provider method/metadata versions and meaningful status—not a new retrieval timestamp, unchanged run ID or a later chain tip alone. Re-fetching identical evidence must not force another confirmation; actual corrected input/method/date/status changes must. Keep raw payload hashes, retrieval/cut times and finalization proof in the private audit record without blindly inserting every changing field into the semantic token.

## Data and integration architecture

One provider adapter each under `api/data/`; a Python-only pure scorer under `api/analytics/`; a private retained source/output store, and one additive source-catalogue entry. Do not overwrite generic BTC/ETH candles with CM fixing prices or retarget existing collectors/caches. Do not route provider calls through direction endpoints or compute scores in React.

Use an explicit private HTF root outside the public checkout, following the existing direction private-store convention. Store bounded raw fetched payloads and metadata content-addressed, plus an atomically replaced materialized score-history artifact with embedded generation/spec/source metadata. Existing atomic Parquet/byte-write conventions should be reused. Readers bind one generation; no multi-file half-update can mix old components with a new aggregate. Source data, keys and owner history remain outside Git.
Normalize private-root containment comparisons but inspect both original and normalized traversals for links/junctions. A completed acquisition is checkpointed into the same immutable object store before scoring; its pending pointer is not a published generation. `--resume` uses that checkpoint without provider calls or resetting budgets, and refuses a changed active baseline. Unknown pending files are preserved rather than replaced.

Daily HTTP budget: CM one bounded tail query; Bitview a small set of per-ID daily tail requests plus sync/version metadata; OFR one official CSV; ETF one documented bounded query. CM at most one request/second; Bitview sequential small requests, no heavy scraping; BGeometrics at most one data query/day for this model, with its shared provider daily/hourly budget respected. Stop on 429 and retain stale data; no parallel-host/IP/key circumvention or new generic retry framework. Backfill is explicit, bounded, resumable and cached; full-history re-download only for required source-method revision/reconciliation, not on every page view.

Future public/commercial deployment or sharing data with another user requires a fresh license review. Nothing in this spec certifies Bitview's third-party legacy rights or changes D-1.

## Verification and acceptance

Before release, narrowly exercise:

1. Source adapters: numeric strings, typed nulls, exact CM next-midnight fixing semantics, Bitview day1 epoch and exclusive-end boundaries, cumulative-to-daily differences, 150d/percent-unit identity, incompatible versions, current partial day and throttling without corruption.
2. Scoring: rank ties/extremes/constant reference, minimum history, no look-ahead, positive scaling invariance of the mining proxy, EMA/RSI seeds and gap resets, week/month closure, halving event/tie boundaries, ETF signed/zero/missing flows, stress release lag and every applicable component missingness.
3. Composite: all +1→100; all 0→50; all −1→0; missing applicable input→unavailable; ETF pre-launch vs warmup profile/denominator; rounded display does not change unrounded result.
4. Provenance/history: actual evidence correction and method-version change invalidate confirmations; prior dated records remain; concurrent update is atomic; source fetch failure does not make old data fresh.
5. Integration: exactly one optional HTF candidate, unchanged generic daily mapping and Perp behavior, no installed config/readings, dates/labels accessible, no `% probability` or action language. Verify the dedicated Bitcoin Context page and the compact homepage link/source in Paper/Dusk, mobile/desktop, keyboard/reduced-motion. Do not redesign the accepted owl/dial.
6. Historical assessment: availability/coverage table first, descriptive factor/aggregate paths only on eligible dates, rank association and forward drawdown/return summaries explicitly non-causal/revised-history where appropriate; report misses and false alarms as research, not acceptance-by-profit or tuning-to-three-lows. Do not block source/scoring implementation on a backtest that requires those implementations to exist.

Permanent tests must protect consumer-visible behavior/boundaries, not source text, copied constants or mock forwarding. Live provider calls remain forbidden in tests. Actual source access is a bounded manual/research smoke, not a test-suite dependency.

## Historical comparison amendment — owner-selected 2026-11-26

- The user selected `fixed_core13`: a separately identified research-only series using the **same thirteen normalized crypto/price components and relative weights**, consistently excluding `financial_stress_ofr`, `etf_flow_proxy` and `etf_flow_price_proxy`. Fixed denominator **7.71**; every included factor is required. No interpolation, varying membership or joining a reduced score onto the primary line.
- Primary `full-16` / historical `pre-ETF-14`, component formulas, Direction source identity/rules and confirmation semantics remain unchanged. Core 13 is not a selectable Direction source or an outage replacement. Show it over its entire eligible history, including overlap, with a separate method identity and exclusions.
- BTC price is retained Coin Metrics `PriceUSD`, day D's fixing at 00:00 UTC D+1, not a venue candle or inferred price. Missing/invalid prices remain missing. Price gets its own labelled USD axis, log by default for the long range; scores retain a separate 0–100 axis. Synchronized inspection reports actual UTC date, price, each profile/value and missing factors; color and stroke patterns distinguish traces.
- All history remains revised-data reconstruction at T(D), with retrospective weights. A visual overlay is **not a causal strategy backtest**; a D score available at D+1 12:30 UTC cannot imply an entry at D's earlier fixing. No invented entries, thresholds, fees or performance claims.
- Store a separately hashed `comparison` artifact in the same immutable generation as existing history/dataset/evidence. GET only reads it. A missing artifact or changed comparison method requires one full-origin **offline** replay; subsequent compatible corrections replace the affected tail. Preserve source observation/collection times and the primary semantic identity.
- Actual investigation: 2022-03-02 is blocked by OFR, before ETF launch; 2024-01-11 additionally has unreleased ETF inputs; 2026-11-17 is blocked by the 136-session ETF-flow window. The pre-2015-05-17 technical warmup is genuine and remains unavailable even in Core 13.
- Missing post-launch/OFR observations are **not proved impossible to recover**. Investigate authentic publisher corrections/archives and preserve provenance/method compatibility before accepting any recovered value. Do not bypass the shared ETF request budget or claim a different stress/fund series is equivalent.

