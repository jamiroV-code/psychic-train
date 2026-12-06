---
name: bitcoin-bottom-htf-evidence
description: "Evidence and source-of-truth reference for Bitcoin Bottom HTF phase program"
date: 26-11-26
metadata:
  node_type: memory
  type: reference
  feature: cycle-regime
---

# Bitcoin Bottom HTF — Evidence Reference

## Authority and scope

This reference carries the user-provided research facts for planning. It is not a verified upstream source contract and does not grant source access or execution authorization. Detailed session research may be found at `local://cycle-math-review.md` if available; inability to read it does not override the facts below.

## D34 placement and existing direction contract

- User classifies Bitcoin Bottom under HTF. Semantic fit is long-horizon accumulation/bottom-condition context, not Cycle and not current trend.
- Score is one aggregate numeric value with provenance; higher means more bottom-like evidence. The methodology's 16 active weights are not 16 confirmations. No complementary top probability, action labels or automatic Bullish mapping.
- Any numeric-to-direction conversion stays optional and owner-configured, pending and explicitly confirmed under D34; no defaults.
- D34 decision: `process/context/decisions.md` (D-33/D-34); direction instrument execution contract: `process/general-plans/active/market-framework_13-10-26/market-framework_direction-instrument_PLAN_22-11-26.md`, especially lines 634–660. The instrument is configurable, has no installed model/default data/confirmations, and is cache-only.
- Existing generic cadence mapping in `api/analytics/direction_sources.py`: 1d→LTF; 1w→MTF; 1m/1q/1y→Cycle+HTF. If score observations are daily, use an explicit source-specific HTF semantic exception without changing generic mappings. Show source daily observation date separately from HTF semantic horizon.
- `api/models/direction.py` accepts optional two-threshold suggestions; direction engine is cache-only. Candidate must not auto-map numeric output to a reading.
- Backend direction observations use a source version, staleness and token digest over metadata/evidence; confirmations bind source version and token. The future candidate must bind the upstream algorithm/version (or immutable local spec hash) into its version/evidence/token so a methodology revision invalidates old confirmations. Its staleness policy must follow verified feed update cadence; do not inherit daily-candle 3-day LTF behavior or assume 48h absent source evidence.
- Existing verified code/test anchors supplied by Main: `api/tests/test_direction.py` exercises backend catalogue/config/confirmation flow; direction UI includes `DirectionWorkbench.tsx`, `DirectionConfigEditor.tsx`, `DirectionDial.tsx`. Targeted direction component test and named E2E spec were not found in the scoped search. Future plan requires permanent focused automated backend+web coverage and a homepage responsive/browser agent-probe; exact paths/commands must be rediscovered during phase research, never guessed.

## Public methodology and limitations

- The public methodology describes 16 weighted signals and a weighted normalized composite, but does not publish complete continuous transforms, exact calibration, source vintages, or complete missing-data rules. The live feed is now reachable; earlier timeout notes are superseded.
- `GET /api/consensusv2/full` returned `model: "consensusv2"`, `signals_available: 16`, `signals_total: 16`, `p_bottom: 79.6`, `composite_score: 0.3896`, and `last_updated: 2026-11-26T13:48:11.410562+00:00` in the inspected response. Per-signal objects expose `id`, `name`, `weight`, `score`, `raw_value`, `raw_label`, `source`, `available`, and `bottom_condition`; this is one observed payload, not a versioned contract. It also contains action/allocation fields, which this integration must ignore.
- The deployed OpenAPI identifies API version `1.0.0`, but successful response schemas are `{}` and `model: "consensusv2"` has no algorithm revision/hash or compatibility promise. `GET /api/consensusv2/breakdown` documents thresholds/proximity and past-low readings; `/api/history/signal` documents per-signal daily score/raw/price history but exposes no date-range parameter. No bulk signal-history extraction was done.
- `GET /api/history?start=...` ignored `start` and returned 3,617 daily composite points from 2017-01-01; output aligned with logistic k=3.5 to ≤0.005011 percentage points. This is consistency evidence only. An older author article documents legacy k=3.0, not the current implementation.
- Current public signal pages and the feed do not resolve all score curves, calibration target/horizon, source vintages, revisions, cache-age semantics, or model version. Current/legacy signal inventories and action guidance conflict; no current executable source or full spec was found.
- Provider findings remain a separate gate: the existing Farside adapter is personal-use-only and computes 5-day sums, while the methodology describes a 10-trading-day window; provider rights, metric entitlements, retention and historical coverage are not established for all inputs.

## Primary public references

- [Bitcoin Bottom methodology](https://bitcoinbottom.app/methodology)
- [Bitcoin Bottom history](https://bitcoinbottom.app/history)
- [Bitcoin Bottom dashboard](https://bitcoinbottom.app/)
- [Historical author article — legacy methodology, not evidence of the current model](https://dev.to/christophzaknuncyber/how-i-built-a-25-signal-bitcoin-cycle-bottom-detector-with-fastapi-supabase-and-nextjs-2ead)
- [Bitcoin Bottom deployed OpenAPI](https://pretty-kindness-production.up.railway.app/openapi.json)
- [Bitcoin Bottom current full feed](https://bitcoinbottom.app/api/consensusv2/full)
- [Bitcoin Bottom per-signal breakdown](https://bitcoinbottom.app/api/consensusv2/breakdown)
- [Bitcoin Bottom composite history](https://bitcoinbottom.app/api/history)
- [FRED legal terms](https://fred.stlouisfed.org/legal/)

## Active signal evidence matrix (current narrative; not executable formulas)

The methodology lists 16 active signals. “Raw measure/source” summarizes its published description; missing details are those not established by inspected material, not proof they are absent in code. Every signal lacks a complete continuous raw-to-[-1,+1] transform, reference distribution/window and clipping rule.

| Active signal | Weight | Published raw measure / source | Most consequential missing formula detail |
|---|---:|---|---|
| MVRV Ratio | 0.93 | Market cap / realized cap (= price / realized price); ETF holdings revalued at ETF cost basis; bottom <0.82; cited sequence 0.42→0.56→0.69→0.78; examples MVRV 1→+0.6, 0.85→+0.84, 1.5→−0.2. | Only sample points, no mapping function; ETF cost-basis adjustment and history/adjustment dates unspecified. |
| Puell Multiple | 0.70 | Daily issuance USD / 365-day average issuance USD; reward × ~144 blocks/day; bottom <0.46 from 0.31→0.39→0.44. | Actual/fixed block count, fees, averaging endpoints and adaptive-threshold rounding. |
| Capitulation (realized losses) | 0.70 | 7-day average realized losses, bps/day of prior-year capital inflows; ≥60 triggers 30-day fade; BGeometrics. | Capital-inflow denominator/sign, event amplitude/decay curve and overlap/reset rules. |
| Long-term Holders in Loss | 0.40 | Share of LTH coins underwater; fires from 30%; BGeometrics. | LTH age boundary, supply denominator and entity/UTXO methodology. |
| Reserve Risk | 0.20 | Price / HODL Bank; low bullish; page says ≤~0.00062 and “90th percentile since 2012”; BGeometrics. | HODL Bank construction and percentile direction/inversion; current pages conflict on active vs merged status. |
| Supply in Loss | 0.93 | Share of BTC last moved above current price; ≥50% fires; BGeometrics / Checkonchain. | Supply universe, vendor reconciliation, time/close basis and mapping. |
| BTC Mining Cost | 0.70 | Price / estimated cost: 90-day mean difficulty^0.45 / daily issuance including fees, fitted constant; fires ≤1.0. | Fitted constant, sample/objective/date, units and fee/price conversion. |
| Weekly/monthly RSI + 200w EMA | 0.85 | 35% weekly RSI, 15% monthly RSI, 50% EMA distance; RSI(14), thresholds 31/42; EMA bottom ~15% below, scaled by bull log-distance, bear ~0.18×. | RSI smoothing/initialization, bar boundaries, EMA seed, exact component maps and bull-peak/reset. |
| Spot ETF Net Flows | 0.40 | Average weekly net flow; details also say sum of last 10 trading days, USD millions, tracked US spot ETFs; outflow >$2bn/2 weeks; from Jan 2024. | Averaging/window and threshold units conflict; tracked products, missing sessions and normalization unspecified. |
| ETF Investor Profitability | 0.65 | EAEAP=Σ USD flows / Σ(flows/BTC price); raw=(price−EAEAP)/EAEAP×100; underwater is bullish; Jan 2024+. | Signed-flow/inventory accounting, starting holdings, withdrawals and denominator behavior. |
| Pi Cycle Bottom | 0.70 | EMA150 / (0.745 × 471-day average); fires <1; cited 2015, 2018, 2022 crosses. | 471-day average type, EMA seed, warmup and crossing-vs-level mapping. |
| Price vs Previous Cycle High | 0.50 | Price / prior cycle ATH close; fires ≤0.90, counted only within 1.3× that high; cited reference $67,526 (Nov 2021). | Cycle boundary/when prior high is fixed; gate behavior outside range and close venue. |
| ATH Drawdown | 0.40 | (lowest intraday low since ATH − ATH close)/ATH close; retain deepest trough through recovery; fires below ~−73%. | ATH reset/update ordering, intraday processing and threshold rounding. This is not current-price drawdown. |
| Financial Stress (6-month peak) | 0.40 | Chicago Fed NFCI via FRED; tightest conditions in last six months ranked against past two years; 100=tightest. | Rank/max operation order, frequency/ties, release lag/vintages and score map. |
| Days since ATH | 0.50 | Days since ATH close; negative first year, neutral ~420, positive year two; curve selected from 12 candidates using history since 2012. | Curve/knots, historical window, reset and point-in-time calibration rules. |
| Halving Cycle Position | 0.20 | Days since latest halving /1458 ×100%; 60–75% bullish; latest date stated Apr 19 2024. | Full curve/transitions, actual-vs-estimated halving and post-1458 behavior; cycle guide date arithmetic conflicts. |

Weights group to **4.56 on-chain** (7 signals), **3.90 market/leverage** (7), **0.70 sentiment/cycle** (2), **9.16 total**. These are weights, not independent confirmations. ETF signals alone total 1.05; ETF-adjusted MVRV adds shared exposure, not an independently measured ETF loading.

## Provider, coverage and legal limits

- Current API availability does not prove permission to reuse its aggregate or underlying inputs. No explicit BitcoinBottom API license/redistribution terms were found in the audited methodology, OpenAPI, or public routes; `/terms` and `/privacy` returned 404. This is “not found in audited locations,” not proof no terms exist.
- User later chose not to contact BitcoinBottom's owner and explicitly authorized research/planning of a separate, clearly labelled best-effort model using public definitions and common-sense design. No owner/provider outreach, account signup, payment, source acceptance, collection, or deployment has occurred.
- CoinMetrics Community access is limited by metric/plan and its Community license is CC BY-NC 4.0; it is not a public-commercial license. Exact entitlement/history for each required metric remains unverified. BGeometrics free use is personal/noncommercial; commercial publishing requires the relevant paid plan/add-on, and redistribution needs an explicit agreement. Checkonchain public charts did not establish API/export rights or redistribution.
- Farside’s terms page was blocked by Cloudflare (403) in this pass; existing repository policy records the table as personal-use-only with no redistribution permission. The repo adapter sets `redistributable=False`; it must not be reused as a public source without rights.
- Binance Vision terms are CC BY-NC-SA 4.0 and restrict commercial use/redistribution; public unauthenticated market-data access does not grant public redistribution rights. Binance direct API candles also do not establish the pre-2017 price history required by some replay calculations.
- FRED API terms require an API key, preserve notices, link/incorporate user terms, and prohibit API-based caching, archiving, and storing FRED content in a database/cache. They also state third-party series rights remain with the series owner and non-personal use requires contacting that owner. NFCI is a third-party Chicago Fed series; commercial display/retention is not approved by the evidence gathered here.
- Existing repository matches cover FRED macro series, Farside ETF flows, and cached ccxt/Hyperliquid daily OHLCV (BTC/ETH first date 2020-08-19 in the provider catalog); no BitcoinBottom, CoinMetrics, BGeometrics, or Checkonchain adapter was found in the searched application/provider directories. These existing sources are not substitutes for the methodology inputs or full-cycle price history.
- The official source exposes no per-signal timestamp/cache age or explicit signal-level revision/vintage contract. Its per-signal history route has no documented date filter; do not bulk-fetch it to reverse-engineer the model.

## Independent-model source and design research (2026-11-26)

The earlier independent-source assessment incorrectly assumed a public commercial product. D-1 and the primary project context establish one-user, noncommercial personal research over Tailscale. That removes a public-commercial licensing prerequisite; it does not waive actual source restrictions, make all private trading use automatically noncommercial, or authorize publishing source data.

The owner explicitly selected `independent_free` in the source-contract form: CM daily fixings, Bitview hosted on-chain metrics with a disclosed **150-day** cohort and oracle valuation prices, OFR instead of NFCI, and a named ETF flow-price proxy. The owner saw Bitview's qualified legacy-price rights/provenance limitation; no rights certification, source equivalence or PIT claim is made.

Current primary source/endpoint/date/version/permission evidence and remaining ETF response gate are maintained in `justowling-htf-sources_REF_26-11-26.md`. The full sixteen-concept calculation contract is `justowling-htf-cycle-score_SPEC_26-11-26.md`; the independent build sequence is `justowling-htf-cycle-score-independent_PLAN_26-11-26.md`. These supersede the earlier nine-input/arbitrary-family-weight proposal and mandatory custom-indexer/public-display prerequisites. No application implementation or activation has occurred.

## Independent model scope decision

- Keep this four-phase BitcoinBottom program faithful-only and blocked on its own authoritative gates. It is not the selected independent implementation plan.
- The independent Justowling source is clearly named/versioned, one optional HTF aggregate, with no BitcoinBottom equivalence claim, calibrated probability, automatic reading or installed defaults.
- Source and calculation readiness are decided in the independent PLAN/SPEC/REF above. Do not reopen obsolete commercial-public/self-hosting blockers or hide an actual unverified source behind “implementation later”.

## Provider coverage cross-check

| Signal group | Public source evidence | Coverage/access and unresolved constraint |
|---|---|---|
| MVRV, Puell | CoinMetrics defines MVRV as `CapMrktCurUSD / CapRealUSD` and publishes Puell/issuance metrics (`PuellMulTot` / `PuellMulCont`). | Community API is keyless with a 10-requests-per-6-second IP limit, but only a metric subset; metric-level entitlement/history was not verified. BitcoinBottom's ETF-adjusted cost-basis component is not established by the standard MVRV metric. Community terms are CC BY-NC 4.0. |
| Capitulation, LTH loss, supply loss, Reserve Risk | BGeometrics lists realized-loss, supply-loss and LTH profit/loss data; Checkonchain publishes supply/profit-loss charts. | BGeometrics free access documents four years, 10 requests/hour and 15/day; insufficient for independent full-cycle/2015 replay. Reserve Risk endpoint and needed history were not established in the free catalog. Checkonchain charts do not prove stable API/export or redistribution rights. |
| RSI/EMA, Pi Cycle, prior-cycle high, ATH drawdown, days since ATH | Binance provides unauthenticated historical klines; these are site-computed from chosen BTC price candles. | Exchange/day-boundary/close conventions and technical-indicator seeds remain unspecified. Binance REST history does not establish the pre-2017 history needed for long replays; Binance Vision terms are CC BY-NC-SA 4.0 and noncommercial. |
| ETF flows and ETF profitability | Farside publishes fund-level daily USD flows and aggregate totals from 2024-01-11; profitability also needs a BTC price series. | Farside exposes a rendered table, not a documented API/feed or reuse license. Flow data alone does not resolve signed inventory/cost-basis accounting. Existing local adapter is 5-day and `redistributable=False`; methodology specifies 10 trading days. |
| BTC mining cost | Current feed identifies mempool.space plus CoinMetrics; observed payload includes a 90-day difficulty average, issuance average, `alpha` and `k`. | Public provider network/issuance inputs do not establish the exact formula, fitted constant, sample/objective or parameter interpretation. Metric entitlement/history and commercial retention/redistribution rights remain unverified. |
| Financial Stress | Chicago Fed NFCI via FRED; weekly series with long historical range. Chicago Fed documents Wednesday updates (Thursday around holidays) and historical revisions. | FRED API key and terms apply; API terms prohibit caching/archiving FRED content, while third-party series rights remain with the Chicago Fed. Point-in-time vintage and retention/display permissions are unresolved. |
| Halving Cycle Position | Calculated from halving date and cycle-day arithmetic. | No external data provider resolves the event-date convention, cycle length, full score curve or post-cycle behavior. |

These provider facts establish plausible raw-input candidates, not the exact inputs consumed by BitcoinBottom or a right to serve provider-derived data. Methodology's stated 00:05/12:05 UTC refresh, CoinMetrics lag and 48-hour fallback are not echoed as per-signal timestamps/cache age in the feed.

## Output, calibration and version conflicts

- Methodology describes `c=Σ(w*s)/Σw` and `p_bottom=100*sigmoid(c*calibration_factor)`, but does not define all transforms, exact calibration factor/intercept, target event/horizon, fitting objective/sample, uncertainty, or missing-data denominator behavior. “Bottom” lacks a single defined event/horizon; the percentage is not proven calibrated probability.
- The current feed provides a timestamp, `model: "consensusv2"`, active-signal count and aggregate values, but no algorithm revision/hash, typed response schema, compatibility guarantees, signal-level update times, source vintages, or explicit reuse terms. OpenAPI `1.0.0` is the API version, not the model version.
- Current feed includes 16 counted signals, but historical signal series are exposed through an unfiltered route with no documented date-range parameter. That route was not bulk-read; access to an endpoint alone does not supply an authoritative formula specification.
- Legacy article describes 25 signals, available-signal weighted mean and logistic k=3.0 (rounded output); current/legacy inventories and action tiers conflict. Do not infer allocation rules or use action fields.
- Availability policy conflicts across the sources: unavailable signals excluded vs cached values up to 48h then excluded; history says unavailable omitted. TTL basis, weekly/release alignment, all-missing behavior and denominator rules remain unspecified.
- The live API is accessible, correcting earlier timeout observations. Its current payload is useful evidence but fails the authoritative/versioned stable-contract gate; the original formulas remain unreproducible.

## Hard implementation gate

Faithful BitcoinBottom reproduction remains blocked unless either:
1. An authoritative, versioned live score feed is accessible with exact value/time/provenance contract; OR
2. Full current executable formula source/spec plus viable, licensed inputs are available.

The owner chose a separate independent model, so those unknown upstream formulas are not its prerequisite. Follow the independent PLAN/SPEC/source REF for its actual gates. Current task is planning/research; no owner/provider contact, signup, payment, production collection, direction configuration/confirmation or deployment is authorized. Source data stays outside Git.

## Source documents

- `process/context/all-context.md`
- `process/MASTER-PLAN.md`
- `process/features/cycle-regime/active/_GUIDE.md`
- `process/context/decisions.md` (D34)
- `process/context/data-sources/all-data-sources.md`
- `process/general-plans/active/market-framework_13-10-26/market-framework_direction-instrument_PLAN_22-11-26.md`
- `.claude/skills/vc-generate-phase-program/templates/umbrella-plan-template.md`
- `.claude/skills/vc-generate-phase-program/templates/phase-stub-template.md`
