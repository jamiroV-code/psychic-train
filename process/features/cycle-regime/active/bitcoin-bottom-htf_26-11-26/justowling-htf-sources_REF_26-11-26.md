---
name: justowling-htf-sources
description: "Verified source evidence and resolved owner-selected free private-use HTF contract"
date: 26-11-26
metadata:
  node_type: memory
  type: reference
  feature: cycle-regime
---

# Independent HTF sources — corrected research

## Scope correction and owner decision

The previous independent plan incorrectly assumed a public commercial product. `process/context/north-star.md`, D-1 in `process/context/decisions.md`, and `current-state.md` establish one-user personal use over Tailscale, no public endpoint and no public deployment planned. Public-commercial distribution is not a prerequisite for this task. This correction does not waive provider restrictions, make privacy synonymous with noncommercial use, or authorize publishing source data in Git.

The owner selected `independent_free` in the interactive source-contract form on 2026-11-26:

- Coin Metrics price fixings; Bitview on-chain metrics, explicitly including its 150-day LTH cohort and chain-estimated valuation prices.
- OFR financial stress in place of NFCI.
- An explicitly named ETF flow-price proxy, not claimed actual investor cost basis.
- Preserve all 16 input concepts and disclose differences from BitcoinBottom.
- Retain Bitview's legacy-price provenance/rights qualification; do not certify those historical rights or claim a fully point-in-time backtest.
- No purchase, signup, owner contact, deployment or actual direction confirmation authorized.

Both external research slices used `openai-codex/gpt-6.1-sol:xhigh`. Original faithful BitcoinBottom gates remain separately blocked; choosing an independent method does not satisfy them.

## Source manifest

| Source | Selected use | Permission and boundary | Observed access/contract |
|---|---|---|---|
| Coin Metrics Community | `PriceUSD`, 1d, BTC; optional comparison inputs, not silently substituted valuation prices | [Official data LICENSE](https://raw.githubusercontent.com/coinmetrics/data/master/LICENSE): CC BY-NC 4.0. Attribute Coin Metrics, link license, identify changes. This plan is for noncommercial personal research; not a commercial/public-product grant. NC is defined by purpose, not network privacy alone. | No-key `https://community-api.coinmetrics.io/v4` works. The generic `api.coinmetrics.io/v4` returned 401 in the price probe. Community catalog says 2010-07-18 through 2026-11-25. Decimal-string metric values; 10 requests/6 seconds/IP; paginate using documented links. |
| Bitview hosted | MVRV, Puell, BTC-weighted loss shares, 150-day LTH loss share, Reserve Risk, realized loss/cap, subsidy, fees, difficulty, block/time metadata | [Terms](https://bitview.space/terms/), updated 2026-11-23: returned data/descriptions/charts CC BY 4.0 insofar as Bitview holds rights; code MIT. Scripts welcome, no account/key/payment; credit Bitview and identify transformations. Third-party legacy-price rights are expressly not granted. No inspected clause expressly prohibits private reuse of computed metrics; upstream-rights clearance remains unproven, not a claim of prohibition. | All ten selected daily series returned two bounded dated observations. Metadata supplies units, nullable indexes and accumulation type. Series computation versions exist; appends/reorgs need not change version. No uptime or stable-schema guarantee. |
| OFR | Published aggregate `OFR FSI`, not underlying commercial market feeds | [Legal notices](https://www.financialresearch.gov/legal-notices/): federal-employee works cannot be copyrighted; credit requested, third-party material remains separate. Use only OFR's published index, no third-party source series or seal/endorsement. | [Official CSV](https://www.financialresearch.gov/financial-stress-index/data/fsi.csv) starts 2000-01-03, header `Date,OFR FSI,...`. [Methodology](https://www.financialresearch.gov/financial-stress-index/) says 33 variables, daily, two-business-day publication lag and revisable values. |
| BGeometrics — ETF only | `/v1/etf-flow-btc`: publisher-reported BTC net-flow aggregate; estimated USD via CM fixing, qualified recent flow/price proxies | [Free plan](https://portal.bgeometrics.com/bguser/free-features.html) explicitly lists this path with no token, last four years, 10/hour and 15/day. [Terms](https://bgeometrics.com/terms/) permit personal projects/research; no unauthorized redistribution/limit circumvention. Actual no-key 200 responses establish this exact route's free access despite older key wording. | Observed array rows `{d,unixTs,etfFlow}`: `etfFlow` is a signed decimal string in BTC, not a per-fund object. Full launch-to-latest query returned 709 rows/721 expected sessions with twelve holes; latest 136 sessions are complete. Daily value reconciles with cumulative net-BTC-flow change. No fund-level/finality certificate: owner selected `reported_local_windows`, and qualification is mandatory. |

### CM exact date convention and evidence

`PriceUSD[D]` is the fixed closing reference rate at **00:00 UTC on D+1**, despite the response timestamp being D 00:00 UTC. It is not the last trade of a venue or an OHLC candle. Metadata: [PriceUSD reference data](https://community-api.coinmetrics.io/v4/reference-data/asset-metrics?metrics=PriceUSD,CapMVRVCur,IssTotUSD); [reference-rate methodology](https://docs.coinmetrics.io/coin-metrics-prices/coin-metrics-prices/reference-rate-metrics).

Small observed samples:

| Day label | PriceUSD |
|---|---:|
| 2010-07-18 | 0.08584 |
| 2010-07-19 | 0.0808 |
| 2011-01-01 | 0.3 |
| 2026-11-24 | 59790.6555823933 |
| 2026-11-25 | 60267.6252996026 |

Observed `PriceUSD[2026-11-25] == ReferenceRateUSD[2026-11-26]`. ReferenceRateUSD Community entitlement is recent-window only; it must not replace full-history PriceUSD. A subsequent single documented history query at 2026-11-26T15:19:14Z returned **5,975 daily rows from 2010-07-18 through 2026-11-25, zero missing dates, zero duplicates, zero invalid/nonpositive values, no next page**. This proves continuity for that observed interval, not immutable history or future availability. Data remained in research memory; no product cache was populated.

Backfill: `/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD&frequency=1d&start_time=2010-07-18&paging_from=start&page_size=10000` on the Community hostname. Refresh the recent tail with explicit dates. Values may be recalculated after errors; preserve fetched snapshots and revision evidence.

### Bitview exact series and observed versions

Base `https://bitview.space`; [OpenAPI](https://bitview.space/openapi.json), [readable workflow](https://bitview.space/llms.txt). Request `/api/series/{id}/day1?start=YYYY-MM-DD&end=YYYY-MM-DD&limit=N` (start inclusive, end exclusive). Response: `{version,index,type,start,end,data}`. `start/end` are **positional indexes**, not Unix timestamps; day1 zero is 2009-01-01, independently documented by [`block_day1`](https://bitview.space/api/series/block_day1). Sample index 6536 maps to 2026-11-24.

Bind an individual response to its requested series ID. Bulk responses lack series IDs; do not rely on undocumented ordering just because one small bulk query looked ordered.

| Series ID | Type/unit; reduction | Version observed | Nov 25, 2026 observed |
|---|---|---:|---:|
| `mvrv` | Multiple; level, all UTXOs | 2129836044 | 1.136569 |
| `puell_multiple` | Multiple; 365 × trailing 24h claimed subsidy USD / trailing 365d claimed subsidy USD, excluding fees; sampled at last block of day | 2260754525 | 0.88466644 |
| `supply_in_loss_share` | Percent 0–100; BTC-weighted share, not UTXO-count share | 2478519934 | 53.618004 |
| `lth_supply_in_loss_share` | Percent 0–100 of **150-day LTH supply**, not total supply | 2478519934 | 45.520298 |
| `reserve_risk` | USD spot / HODL bank; null at zero bank | 3913808119 | 0.00095525826 |
| `realized_loss_cumulative` | Cumulative USD; day difference gives calendar-day loss | 3756535794 | 890917916677.6 |
| `realized_cap` | USD level; creation-block price accounting | 3756535794 | 1066826910564.87 |
| `subsidy_cumulative` | Cumulative BTC; claimed subsidy, not scheduled subsidy | 2814527248 | 20117458.54155096 |
| `fees_cumulative` | Cumulative BTC; day difference gives calendar-day fees | 146500773 | 300887.67737066 |
| `difficulty` | Difficulty level at final block | 1224771229 | 134823837323272.66 |

`realized_loss` itself is a per-block flow with height index only: do not treat it as a daily total. Difference `realized_loss_cumulative` on consecutive daily observations of the same compatible generation. Two observed levels for Nov 24/25 give Nov 25 loss `1,519,595,957.14` USD (floating-point implementation may differ at final cents).

`first_height/day1` locates day boundaries. Its metadata says empty periods use the next populated period's first height. Verify strictly advancing consecutive boundaries rather than manufacturing zero-flow days. For a complete day D, final height is `first_height[D+1]−1`; require it to be computed and at least six blocks behind the observed tip before publication. Observed boundaries: Nov 25 = 977436, Nov 26 = 977596; sync at inspection had indexed/computed/tip 977691 and zero blocks behind.

Verified raw halving-block timestamps:

| Height | Unix seconds |
|---|---:|
| 210000 | 1354116278 |
| 420000 | 1468082773 |
| 630000 | 1589225023 |
| 840000 | 1713571767 |

Use UTC dates derived from these timestamps. The fourth halving is 2024-04-20 UTC, not the Apr 19 US-local label.

### Bitview qualifications, not hidden substitutions

[Oracle source](https://github.com/bitcoinresearchkit/mono/tree/main/crates/brk_oracle) describes chain-derived price estimation after height 340000, with a legacy exchange-price seed before then. It is not CM's reference rate. The 2012–early-2015 legacy record has undocumented original source/terms; the provider expressly cannot clear third-party rights. The owner saw and selected the qualified independent route; this is not legal certification or a right to redistribute third-party legacy prices.

Use provider-native on-chain valuation ratios internally consistently, and CM prices for the price-structure factors. Preserve 150-day labels, oracle provenance, metric metadata, versions and input hashes. Do not present the metrics as 155-day Glassnode/BGeometrics-equivalent or ETF-adjusted MVRV. Historical series may be recomputed by version changes or reorgs; no as-published historical vintage guarantee exists.

## Rejected prerequisites and alternatives

- A local full node/custom UTXO indexer is **not required** for the selected hosted path. BRK self-hosting is Linux/macOS and needs complete node block files, substantial extra disk and memory; not a dependency for this Windows private site.
- Public-commercial redistribution permission is outside the current project, not a mandatory build gate. No external data is to be committed in the public source repository.
- FRED's [current legal page](https://fred.stlouisfed.org/legal/) prohibition (p) expressly forbids storing/caching/archiving FRED Content. Earlier notes incorrectly framed it as API-only; private use does not automatically waive it. Do not use FRED in the new model. Existing unrelated FRED consumers are not modified by this task.
- Chicago Fed's direct NFCI CSV is reachable but its legal reproduction clause excludes private/commercial gain. The owner chose OFR instead; do not call OFR NFCI or reproduce NFCI's exact behavior.
- Coin Metrics has MVRV, market cap and issuance, but not all requested holder/loss metrics in Community. MIT clients do not change its CC BY-NC data license.
- BGeometrics free MVRV/Puell probes returned `delayed:true` at 2026-11-19 despite the current date being Nov 26. Do not substitute those for current Bitview observations.
- BGeometrics `/etf-btc-total` is **cumulative net BTC flow**, not daily USD flow or actual holdings. `/etf-holdings-usd` is described as USD daily flows but its free entitlement and units multiplier were not established. Neither is the selected fallback for `/etf-flow-btc`.
- Existing Farside adapter/cache is private-use tagged, but no primary provider permission for automated reuse/retention was established in this pass. It is not used to bypass ETF licensing or the BGeometrics rate limit; no existing cache is deleted or changed.
- CryptoETF.today explicitly permits Free personal use/retention with attribution, but requires a key and only provides 30-day free history; no signup/payment was done. DefiLlama ETF API is paid. A third-party MCP server's MIT code does not clear Farside input rights.

## Research verification and resolved ETF source gate

All source probes were read-only public requests; no product/cache/config/history write, signup, payment, deployment or owner/provider contact. After HTTP 429, one probe waited a conservative hour and returned 200 at 15:57:51 UTC. Subsequent bounded history/reconciliation requests stayed within exposed 10/hour,15/day limits; paid fund-level access returned 403 and was not bypassed. Exact source/gap/quality results and the owner's final contract choice are below. No missing ETF value was zero-filled or dropped from an otherwise claimed complete window.

## Calendar, smoothing and arithmetic research proof

- A throwaway calculation against the published OFR CSV and `exchange_calendars==4.13.3` counted 6,809 rows from 2000-01-03 through 2026-11-24, versus 6,765 XNYS sessions: **46 extra OFR holiday dates and two absent XNYS dates** (2022-02-25, 2024-02-14). OFR dates must not be equated to stock-exchange sessions or discarded on holidays.
- The chosen stress measurement window requires every one of 126 expected XNYS-session observations but also includes real extra OFR rows in its date interval. A reference is the previous 504 expected XNYS positions, not the previous 504 surviving values. At the observed latest date, all 504 reference peaks were valid; the peak was −0.449 and the normalized component was −0.36111111111111116. This is a revised-history formula smoke, not an installed reading, return test or predictive validation.
- The known 2024-02-14 hole correctly makes its required peak window unavailable. The modeled OFR stale-floor date at 2026-11-26 12:30 UTC is 2026-11-20 under the declared conservative three-federal-business-day convention. This is a model assumption, not OFR's reported release timestamp.
- The calendar correctly excludes 2025-01-09, gives 2026-11-27's early close as 18:00 UTC, and gives 2005-03-15's pre-2007-DST close as 21:00 UTC. Existing LSE calendar rules expressly omit special closures and do not implement historical DST, so they cannot supply this feature's complete historical session contract unchanged.
- [Calendar package 4.13.3](https://pypi.org/project/exchange-calendars/4.13.3/) metadata states Apache-2.0, Python >=3.10,<4. Research used an isolated `uv run --no-project` environment; the project dependency/lockfile was not modified. The future feature pins this calendar rather than inventing new holiday rules.
- An actual call to existing `compute_rsi`, using installed pandas-ta-classic 0.8.32, returned 100 for 15 increasing closes, 0 for 15 decreasing closes, and undefined for 15 constant closes. Passing two runs across an internal NaN yielded 35.033737734232616 instead of the separately seeded second run's 0: the SPEC therefore requires contiguous-segment preparation without modifying the shared RSI.
- A separate 34-assertion throwaway arithmetic probe checked 9.16/8.11 weights, aggregate extrema/neutral, each missing applicable component, midrank ties/constant/extremes, positive scale invariance, future-append exclusion, Bitview/CM date conventions, cumulative loss differencing and ETF positive-flow proxy denominator boundaries. These are specification probes, not product tests or evidence that a scorer is implemented.
- Independent reviews found the RSI gap, old-period carry, ATH-history completeness, reference-position counting, halving-gate ordering, OFR release-time/calendar and per-series-version ambiguities; the SPEC was fixed. Re-review found no further blocking mathematical defect, and historical-cut/grace direction was then made explicit. ETF identity was subsequently verified and its source limitations settled by the owner's `reported_local_windows` choice; final two-factor/clock review is recorded with the build-readiness verdict.

### Full selected on-chain history feasibility

At 2026-11-26T15:22:27Z, ten sequential per-ID requests to the documented Bitview daily-series API (one-second spacing, explicit 2010-07-18 inclusive / 2026-11-26 exclusive range) each returned start index 563, end 6538 and 5,975 values. Data stayed in research memory, not the application's private store or Git. All observed computation versions matched the earlier samples.

The recent **1,855-day** interval needed to cover the four-year rank plus the longest loss-pressure raw dependency had **zero null/nonfinite values in every selected series**. All four cumulative series had zero negative adjacent-day steps over the inspected range. This establishes viable observed history, not a guarantee of future uptime or source immutability.

Early null counts were MVRV 29, Reserve Risk 29 and Puell 394; other selected series had none in this range. Those undefined/warmup observations remain null and must never be zero-filled. Small observed current values alone would not have established this continuity.

## ETF result and explicit owner-selected resolution

The rate-respecting request returned HTTP 200 at 2026-11-26 15:57:51 UTC with:

```json
[{"d":"2026-11-24","unixTs":"1.7954784E9","etfFlow":"-3608.74268560"}]
```

This is one reported aggregate, not the fund-level schema suggested by the shared documentation prose. A bounded no-key query from 2024-01-11 to 2026-11-26 returned 709 unique dated rows, no extra non-XNYS dates, no nonnumeric flow strings, and no mismatch between the day label and Unix timestamp. Latest date was 2026-11-24. All 709 flows are nonzero; absence of a day must **not** be inferred as a zero.

Expected XNYS sessions: 721. Missing dates: 2024-10-31; 2024-12-13,20,24; 2025-01-15,03-04,04-04,08-12; 2026-02-05,04-22,04-28,05-05. The free cumulative route `/etf-btc-total` has the same holes. Its 2026-11-23/24 levels were 599865.91355625 and 596257.17087066 BTC; the difference agrees with the reported Nov 24 flow to rounding. Across a missing date, cumulative change minus the next reported daily flow is approximately zero: that does **not** establish a genuine zero on the missing date or permit reconstruction.

The fund-level `/etf-holdings-btc` probe returned **403 INVALID_TOKEN / subscription required**. No token was created and no restriction bypassed. There is no free fund-completeness/finality certificate in the scalar response. The selected definition is therefore explicitly the publisher-reported aggregate proxy, not a verified final total across every active fund.

The owner was shown the 709/721 coverage, twelve holes, complete recent 136 sessions, and unavailable finality/fund-level access. They explicitly selected **`reported_local_windows`**: keep all sixteen concepts; use qualified reported/revisable aggregates and transparent complete recent-window transforms instead of ranking incomplete historical windows; retain every historical hole as unavailable. No account, payment, contact or deployment authorized. This is an approved change to the independent method, not evidence that BitcoinBottom's method was reproduced or source holes disappeared.

The SPEC consequently defines two non-fitted ETF transforms: signed mean 10-session estimated USD flow scaled by mean absolute flow over the immediately preceding 126 sessions, through negative tanh; and the symmetric price distance `(E−P)/(E+P)` from the positive-net-flow-weighted price over 126 complete sessions. These do not need a second layer of sparse historical-percentile windows. Missing required session →unavailable; no partial-window normalization.

Actual recent-window research smoke: required 136 sessions begin 2026-05-13 and end 2026-11-24, with no missing dates. Prior-126 mean absolute estimated daily USD flow 232633876.05394432; last-10 estimated flow −3413921052.0004287; normalized flow component 0.8991010371648038. Positive-flow-weighted price 75585.72762805535; symmetric price component 0.1166752403268737. These are throwaway feasibility calculations, **not installed readings, a full aggregate or predictive/return validation**.

Freeze the source adapter to ISO day `d` and finite signed decimal/scientific `etfFlow` BTC strings; no currency/comma coercion or unrelated total-field fallback. If optional `unixTs` is present, it must represent the same UTC day; observed scientific timestamp strings are valid. Preserve raw precision and source qualification. Record missing/error/known-partial states; do not assert independent completeness or irreversible finality. Historical availability is a declared next-session-close assumption, while forward availability uses actual first-seen timestamps.

There is no remaining source-selection, price-history, node/indexer, owner-contact, paid-access or unpublished-formula prerequisite for building this **qualified independent private-use model**. Provider outages, known historical holes, revision/legacy-rights qualifications, limited historical validation and the later implementation/operational acceptance gates remain explicit limitations—not facts erased by that build-readiness decision.

### Final review disposition

`PriceRights` returned **PASS FOR BUILD — source/clock scope** and `OpenChain` returned **PASS FOR BUILD — revised ETF math/windows/missingness** after the owner-selected contract and all fixes. Both were Sol 6.1 read-only reviews, not product-test reruns. No remaining source-selection, release-clock or mathematical blocker was found for this qualified independent model.

An additional eleven-assertion throwaway ETF proof passed: flow signs, true-zero reference behavior, nonzero/zero-scale unavailability, price equality/sign, scale invariance, invalid denominator and bounded outputs. Together with the earlier arithmetic, installed-RSI, actual OFR/calendar and current ETF-window probes, this supports planning/build readiness, not a deployed system or validated forecast.

The ETF packet first observed at 15:57:51 UTC cannot prove availability at that day's 12:30 cut. Forward/as-received use requires a later actual cut; older reconstruction uses the explicitly modeled availability assumption. Review acceptance does not clear Bitview's third-party legacy-price rights, expand CM's NC purpose restriction, certify ETF fund completeness, or approve any production action.

## Missing-observation recovery investigation — 2026-11-27

The owner asked whether the missing data could be retrieved. **Not proved impossible; no missing value has yet been authentically recovered.** Retained source omissions are not automatically genuine zeros or non-trading days.

- The [official OFR chart script](https://www.financialresearch.gov/assets/js/fsi/fsi-indicator.js) loads the separate [official JSON dataset](https://www.financialresearch.gov/financial-stress-index/data/fsi.json). Both target UTC timestamps (2022-02-25, 2024-02-14) are absent there, including the component series; the CSV-only parser is not the sole source of these omissions.
- Internet Archive's CDX catalogue identified real captures of the original official `fsi.csv`. The [2025-05-26 capture](https://web.archive.org/web/20250526092037id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv) also jumps from 2022-02-24 to 2022-02-28, and from 2024-02-13 to 2024-02-15. The [2022-05-13 capture](https://web.archive.org/web/20220513162756id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv) already lacks 2022-02-25. These specific copies cannot repair those dates; they do not prove every possible archive lacks them.
- The [official revision workbook](https://www.financialresearch.gov/financial-stress-index/files/FSI_Revision_History_2023-06-27.xlsx) has no matching 2022-02-25 row. It documents a substantive funding-variable replacement/revision from 2022 onward. An arbitrary old vintage must not be spliced into the current index as if method-identical; see the [official transition paper](https://www.financialresearch.gov/working-papers/2023/06/27/transition-alternative-reference-rates-in-ofr-financial-stress-index/).
- A CDX query for archived `bitcoin-data.com/v1/etf-flow-btc*` returned one successful distinct capture: [2024-11-01 `/last`](https://web.archive.org/web/20241101195844id_/https://bitcoin-data.com/v1/etf-flow-btc/last). Its actual observation is **2024-10-30**, not the missing 2024-10-31; it is not a recovered hole. The documented free API/CSV capabilities do not establish that a missing date exists in another representation. No extra live ETF data query, paid route, account, provider contact, host/IP/key rotation or budget reset was attempted.
- Provider correction, a separately authenticated compatible archive, or a newly approved alternate definition could still change the result. No accessible qualifying replacement was established in this bounded investigation. Another macro index, aggregate from different funds, interpolated day, cumulative difference across a hole, or old-method vintage would change the data/method, not recover the missing observation.
- Before US spot ETF launch there is no corresponding observation to retrieve. Early technical warmup is separately insufficient history. Neither is repaired by a different line color. The approved fixed Core 13 benchmark makes a **different, consistent research profile** visible while retaining genuine primary gaps.

One search backend exhausted its free tier and returned a generated fallback about unrelated SPY ETFs. It was excluded as evidence and reported as a tool issue; no suggested signup/key action was performed. The conclusions above rely on the linked primary/archived resources actually inspected.

### Deeper recovery after the logarithmic-price report — 2026-11-27

**Result: zero qualifying OFR observations and zero of the twelve missing ETF flows recovered.** This is a bounded negative result, not proof that a future provider correction or another authentic compatible archive cannot exist. No primary scoring rule, reference window, source definition or missingness rule was relaxed.

**OFR:** the [USMacro daily payload](https://usmacro.com/api/history/ofr_fsi_aggregate), documented as extraction from the official headline CSV rather than FRED, contains neither 2022-02-25 nor 2024-02-14. Its adjacent observations agree with the current revised official series. An [independently retained raw OFR CSV](https://github.com/we72028-jpg/rcse-residual-spectral-entropy-replication/blob/main/results_final/raw/ofr_fsi.csv) also lacks both rows; its acquisition code saves the official bytes before preprocessing. Repository/run timestamps are retention evidence, not certified historical OFR publication times.

Additional actual official captures checked: [2022-04-16 JSON](https://web.archive.org/web/20220416030727id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.json), [2022-07-02 CSV](https://web.archive.org/web/20220702085320id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv), [2023-07-13 revised CSV](https://web.archive.org/web/20230713213102id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv), [2024-04-28 JSON](https://web.archive.org/web/20240428213029id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.json), [2024-05-20 CSV](https://web.archive.org/web/20240520102921id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv) and [2024-06-17 CSV](https://web.archive.org/web/20240617185957id_/https://www.financialresearch.gov/financial-stress-index/data/fsi.csv). Each target-covering copy omits the corresponding date. Old/revised neighbors differ across the documented 2023 funding-variable transition; matching current-vintage neighbors are required, not assumed. A 2024-02-17 capture ends on February 13 and therefore cannot establish a February 14 omission by itself.

Other OFR paths did not establish usable replacements: the regional chart uses the same official JSON; official metadata searches exposed no alternative FSI mnemonic; one advertised alternate file returned 403; wrappers download the existing CSV; a candidate raw dataset is empty; another exposes only a component; forward-filled processed outputs are not authentic observations. MacroMicro's weekly Sunday representation cannot establish the missing daily observations. YCharts requests returned 405 and its [terms §4.5](https://get.ycharts.com/terms-of-use/) do not establish permission for this automated private-network retention workflow. No restriction was bypassed, account created or commercial underlying feed reconstructed.

**ETF:** the [actual embedded provider chart](https://charts.bgeometrics.com/graphics/etf.html) loads separate BTC-flow, USD-flow, holdings and price assets. Its [signed BTC-flow payload](https://charts.bgeometrics.com/files/flow_btc_etf_btc.json) omits all twelve targets. Five overlapping dates agree with the approved retained API snapshot to its eight-decimal precision; this limited comparison is not exhaustive reconciliation or proof of identical fund coverage. The [2026-11-15 archived flow payload](https://web.archive.org/web/20261115204937id_/https://charts.bgeometrics.com/files/flow_btc_etf_btc.json) also omits all twelve, while a neighboring November observation demonstrates subsequent revision.

Nine date-bounded, immutable versions in [the provider's GitHub history](https://github.com/BGeometrics/bgeometrics.github.io) were inspected from November 2024 through May 2026. No target observation was recovered; the [2026-05-09 version](https://raw.githubusercontent.com/BGeometrics/bgeometrics.github.io/546e320efb7fd89a6901df6c7d49cb36c22acee1/files/flow_btc_etf_btc.json) lacks all twelve. Some earlier copies end before a target and are individually inconclusive. Older overlapping values also differ materially, including a sign change, so historical vintages cannot be silently spliced into the current generation. Further archive-only original-host prefixes yielded no additional qualifying payload; no live API alias was queried.

The provider's [total-balance asset](https://charts.bgeometrics.com/files/total_btc_etf_btc.json) **does contain observations on all twelve dates**, but these are BTC holdings levels, not the approved net-flow observations or the API's cumulative-flow representation. Holdings changes require fee/settlement/scope/revision accounting; a difference of balances would be a new proxy, not recovered flow. The issuer's [IBIT holdings download](https://www.ishares.com/us/products/333011/ishares-bitcoin-trust-etf) is likewise one fund's holdings, not the approved aggregate. Neither was imported.

[BGeometrics terms](https://bgeometrics.com/terms/) and the [repository license](https://raw.githubusercontent.com/BGeometrics/bgeometrics.github.io/af41ed3dfb575e60e47e43cfa5908045170dd976/LICENSE.md) do not grant a recurring static-site harvesting pipeline or public redistribution. No new collector, extra live BGeometrics data API attempt, paid route, identity/IP rotation, budget reset, Farside retention, provider contact or source-data publication occurred. Exact recovery still requires authentic compatible dated observations; choosing holdings or a separately licensed cash-flow definition instead would require an explicit method/source decision.
