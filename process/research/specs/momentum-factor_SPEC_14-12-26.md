---
name: spec:momentum-factor
description: "Momentum factor SPEC (r1.2): mines the owner's Hyperliquid momentum research (Dutch-translated upload, 14-12-26) into one feature that slots into the existing quant-platform steps instead of a parallel stack. Three tiers split on D-2: (1) verdict-free 'Trailing returns' data for every Pair Trading universe coin and every ticker on the equities list (monitoring pages); (2) a point-in-time cross-sectional factor engine (Top-25/Top-50 Hyperliquid core perps, vol-scaled and funding-adjusted scores, capped inverse-vol legs, 80/70-20/30 hysteresis, 7 daily tranches, dead zone, cost and funding ledger) as Step 1/2/5/6 addenda; (3) a research route /research/momentum with dispersion, attribution, churn, timing-luck and power panels under DSR/MinTRL governance. Execution stays out of scope (D-42 is BTC/ETH long-only)."
keywords: momentum, cross-sectional momentum, time-series momentum, hyperliquid, perpetuals, funding carry, carry-adjusted score, vol-scaled return, skip window, quintile, hysteresis, tranches, timing luck, dead zone, capped inverse volatility, beta gap, dispersion, survivorship, delisting, hyperps, hip-3, equities, xyz, 52-week high, deflated sharpe, mintrl, psr, n_eff, pre-registration, binance usd-m, cross-venue validation, d-2, d-40, d-44, pair trading screen, research route, okabe-ito, wcag
date: 14-12-26
revision: r1.2 (14-12-26) — independent validator pass (PASS WITH PATCHES: 0 critical, 8 high, 13 medium, 5 low), every finding patched here and in the step-spec addenda and D-44; wired into Steps 1, 2, 5, 6, 7, 8, 9 and the governance draft. r1.1 (14-12-26) — owner-supplied handover brief (feedback1.md) reviewed; governance strip names the candidate and net/gross Sharpe; review log added. r1: first draft from the research upload, checked against main 5d4b4b7 and the quant/pair-trading specs in project files
status: VALIDATED-DRAFT r1.2 (validator pass 14-12-26, all patches applied; owner decisions Q2–Q9 settled 14-12-26 (all as recommended; Q8 = B); D-44 approved 14-12-26). No PLAN, no code. Depends on D-39 and D-40 (governance-d39-d42-draft.md) and D-44 (approved 14-12-26).
---

# Momentum factor: trailing-return data, a point-in-time factor engine and a research terminal (SPEC)

**STATUS: VALIDATED-DRAFT r1.2** (validator PASS WITH PATCHES, all applied; owner decisions Q2–Q9 settled 14-12-26 (all as recommended; Q8 = B); D-44 approved 14-12-26). Spec only: requirements, contracts, definitions, sequencing and acceptance gates. No PLAN and no
production code. Every slice below is an **addendum to an existing quant step or Pair Trading slice**, never a second
stack: data lands in the Step 1 lake, transforms in the Step 2 registry, replays in the Step 5 engine, statistics in
the Step 6 ledger, and the research page next to Step 6's `/backtest` and Step 8's `/research`.

**Markers** (same meaning as in the quant specs): `[STEP-n SYNC]` an amendment that must land with or before step n;
Narrative and Pair Trading facts are synced to main 40987387 (22-12-26);
`[SPIKE]` a provider or library behaviour that MF-0 must prove before PLAN relies on it; `[PLAN VERIFY]` a repo fact
PLAN re-reads; all owner decisions are settled (section 20).

---

## Summary

The owner asked for momentum data on every coin of the Pair Trading universe and on the equities list, using all the
alpha in the research, fitted into the quant plan. This spec delivers that as three tiers, split exactly where D-2
("show data, not verdicts"; it names "trend/momentum tags") draws the line:

1. **Monitoring tier (D-2, no labels).** A "Trailing returns" column group on the Pair Trading Screen (69 on 22-12-26, about 74
   coins) and a matching panel on `/equities` (up to 30 tickers): past returns over 7, 14 and 21 days, the
   skip-one-day variant, return per unit of 30-day volatility, distance to the 28-day high, funding paid over the same
   window and the return net of funding, each with its cross-section `RangeTrack` and own-history `share_below`.
   Measured values only. No quintile, rank number, score, basket, state or colour that judges. The first part
   (bar-derived columns) needs no new collector and can ship right after PT-UI-2.
2. **Research tier (D-40 research routes).** The research's factor, built point-in-time on Hyperliquid core perps:
   eligibility (60-day age, volume, no Hyperps, no HIP-3, delisted kept until their last bar), Top-25 / Top-50 by
   30-day traded notional, a vol-scaled score with an optional funding-carry tilt (`λ = 0.25` fixed prior), quintiles,
   80/70–20/30 hysteresis, seven daily tranches, capped inverse-volatility legs (`w_cap` 0.25 / 0.15), a 1.5 % NAV dead
   zone, a weekend-aware maker/taker cost ladder, hourly funding per leg, isolated margin and liquidation per leg and
   delisting settlement. It runs as a new Step 5 job kind `xs_factor`, every run is a Step 6 trial, the campaign is
   pre-registered (6 trials, one named candidate), validated first on Binance USD-M 2020–2026 and then on Hyperliquid as a frozen
   transfer test, and shown on `/research/momentum` with a governance strip that states T, MinTRL and DSR.
3. **Execution tier: none.** D-42 scopes execution to BTC and ETH, long-only. A multi-asset long/short factor needs a
   new owner decision; this spec only records what that decision would have to cover (section 12).

Equities are handled honestly: the equities list is at most 30 names, so cross-sectional quintiles are noise; the
monitoring panel shows the literature-standard time-series windows (1, 3, 6 and 12-minus-1 months, distance to the
52-week high) next to the crypto windows, and the research tier only accumulates history for a later HIP-3 equity
campaign (MinTRL makes one impossible before 2029 at today's depth).

**What the research gets wrong** (section 1.3): it could not read the repo, so its D-2 / D-3 / step mapping is wrong
(D-2 is the no-verdict rule, D-3 the 30-coin screener cap, Step 2 is the catalog, not a factor engine); its `/screener`
factor terminal would break D-2 on a monitoring page; its Q5/Q1 colours fail contrast on the site's light ground
(2.27:1 and 2.22:1); its hourly design assumes 81 weeks of hourly history that Hyperliquid's free API does not serve
(5,000 candles: 208 days at 1h); 0xArchive's factor API is paid; and its reference code has 11 defects (section 1.4).

---

## Source hierarchy and conflicts resolved

Order used (higher wins): (1) `main` at `5d4b4b7` (14-12-26, PR #292 merged); (2) `process/context/{decisions,
north-star}.md`, `api/tests/tooling_guards/`, `api/tests/pair_trading/no_verdict.py`; (3) the quant specs in project
files: Step 1 r5, Step 2 r3, Step 5 r3, Step 6 r2.2, Step 7 r2.1, Step 8 r2.1, Step 9 r2, Step 10 r2, Step 11 r2.1,
governance D-39..D-42 r3, ops laptop server r2.1 (claims D-43); (4) Pair Trading: Timetable v2 rev 2.1 (FROZEN), UI
upgrade rev 2.3 (VALIDATED-DRAFT); (5) external docs read 13–14-12-26 (section "Sources checked"); (6) the research
upload. Code read: `api/data/pair_trading/{universe,bar_store}.py`, `api/analytics/attention/universe.py` (`TOP_N =
100`), `api/data/{watchlist,equities_store,equities_hyperliquid,equities_instruments,equities_prices}.py`,
`api/analytics/equities_board.py`, `api/data/perp/{hl_snapshot,daily_store}.py`,
`api/data/perp/sources/hyperliquid_funding.py`, `api/analytics/regime/btc_legs.py`, `api/data/freshness.py`.

| Research says | Higher-ranked source says | Used here |
|---|---|---|
| D-2 = "data integrity and PIT determinism", D-3 = "reproducibility and statistical governance" | `decisions.md`: D-2 "Show data, not verdicts" (bans "trend/momentum tags", scores, signal agreement); D-3 "Hard cap of 30 screener coins" | D-2 decides the tier split (section 2). D-3 is untouched: nothing here adds a screener coin. PIT rules come from Step 1, statistical governance from Step 6. |
| Step 1 = ingestion, Step 2 = factor engine, Steps 5–6 = API and `/screener`, Steps 9–11 = verification and release | Step 1 lake, Step 2 catalog + transforms, Step 5 backtest engine, Step 6 validation + `/backtest`, Steps 7–8 AI firewall + `/research`, Steps 9–11 execution | Each research deliverable is re-homed to the step that owns that kind of work (section 14). |
| The factor terminal lives on `/screener` | `/screener` is a D-2 monitoring page; D-40 confines labels, scores and backtest statistics to `/backtest` and `/research` | Factor terminal on `/research/momentum` (D-40 + D-44). Monitoring pages get the measured values only. |
| Extend `BANNED_COPY_RE` with momentum words | `BANNED_COPY_RE` guards dataset metadata only (`test_freshness_coverage_guards.py:39`); payload words are guarded by `no_verdict.py` (`FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS`) and labels by `LABEL_PATTERN` | `BANNED_COPY_RE` unchanged (D-40 says so). A `MOMENTUM_WORDS` list joins the Pair Trading gate for the new payloads (section 6.5). |
| Okabe-Ito `#56B4E9` (Q5) / `#E69F00` (Q1), Cividis heatmaps | Site and section tokens are locked (`--pt-ink-long #2463a0` / `--pt-ink-short #8a6000`, OKLab neutral ramp); `globals.css` changes only with owner approval | Long / short inks reuse the section tokens (they are Okabe-Ito-family blue and amber, and pass contrast). No new palette. |
| Momentum data starts 24-05-2025 at hourly resolution | Hyperliquid `candleSnapshot` serves "only the most recent 5000 candles" (docs, 13-12-26): 208 days at 1h, 833 days at 4h; 0xArchive's history is a paid plan | Signal grid is 4h (section 5.1, Q3); 1h is captured forward only. |
| Rebalance at 14:00 UTC | 14:00 is not on the 4h grid | Decisions at 17:00 UTC on the closed 12:00–16:00 bar (inputs committed by ≈ 16:35, 4.6), still inside the EU/US overlap (US cash open 14:30 UTC in winter, 13:30 in summer). |
| "Passive" maker execution | `passive` is in `LABEL_PATTERN` and `VALUE_WORDS` | "maker (post-only, ALO)". |

---

## Facts verified (14-12-26)

| # | Fact | Source | Consequence |
|---|---|---|---|
| V1 | HL funding: `F = P_avg + clamp(I − P_avg, −0.0005, 0.0005)`, interest 0.01 % per 8 h (0.00125 %/h), premium sampled every 5 s, paid hourly at 1/8 of the 8 h rate, **cap 0.5 %/hour**, payment `size × oracle_px × rate` | HL docs, Funding | Matches Step 5 d2 (`|r_h| ≤ 0.005`). Funding is booked against the oracle, not the mark. |
| V2 | HL perp fees (base, 14-day weighted volume): Tier 0 taker 0.045 % / maker 0.015 %; Tier 1 (>$5M) 0.040 / 0.012; Tier 2 (>$25M) 0.035 / 0.008; one tier across perps, HIP-3 and spot; HIP-3 deployers may add 0–300 % fee share | HL docs, Fees | Cost ladder (8.7) uses Tier 0 (Step 5 d1 constants). HIP-3 fees are per-deployer: equity research must read the market's own fee, else `fee-unknown`. |
| V3 | `candleSnapshot`: "Only the most recent 5000 candles are available"; intervals 1m…1M incl. 1h, 2h, 4h, 1d | HL docs, Info endpoint | 1h ≈ 208 d, 4h ≈ 833 d, 1d ≈ full history. |
| V4 | Time-range responses return at most 500 elements; paginate by last timestamp | HL docs, Info endpoint; repo `hyperliquid_funding.py` (19-day windows) | Funding backfill = ⌈hours / 500⌉ calls per coin. |
| V5 | REST weight limit 1,200 per minute per IP; most info requests weight 20; `fundingHistory` +1 per 20 items; `candleSnapshot` +1 per 60 items | HL docs, Rate limits | Budget in 4.6. Shared with the existing perp, narrative and Pair Trading collectors. |
| V6 | 0xArchive factor: every HL core perp listed at that hour incl. delisted, ≥ 60 d history and volume in the prior month; lookback 7d or 14d with no default; score = return / 30-day hourly vol; quintiles; long Q5 / short Q1; inverse-vol-style weights per side summing to 100 %; Saturday 00:00 UTC rebalance, live 01:00; data from 24-05-2025 01:00 UTC; returns "before fees and funding"; Build plan, one credit per call; no skip period mentioned | 0xArchive product page | Our M0 trials replicate this definition from free data (8.1). We never call the paid API (North Star "free tiers"). |
| V7 | Pair Trading universe = the narrative path's eligible list from the CoinGecko top-100 snapshot (`attention/universe.py TOP_N = 100`, stablecoins, wrapped and reference rows excluded), about 74 coins at the time; 69 on 22-12-26, when the rule on exchanges was dropped | repo | "Every coin in the universe" = this list (section 3.2). |
| V8 | `bar_store`: series per `(coin, source, market)`; fetched 1m/15m/1h/1d; retention 1h 730 d, 1d unlimited; source order binance-spot, binance-usdm, bybit-spot, bybit-linear, hyperliquid-perp, … | repo | Monitoring columns read these bars, so no new collector (section 6). |
| V9 | Equities list: `api/data/equities.json`, own 30-ticker cap; prices from HL `xyz` HIP-3 perps (continuous), LSE spot, ECB reference; `TAIL_LIMIT["1d"] = 500` | repo | Equity windows up to 12-minus-1 months fit in 500 daily bars. |
| V10 | `api/data/perp/` holds funding and snapshots for BTC and ETH only | repo; Step 1 F13 | All-perp funding is new data (section 4). |
| V11 | `no_verdict.py`: `FIELD_WORDS` include score, rank, signal, outperform, leader, laggard, strong (via `COMOVE_WORDS`), weak, alpha; `LABEL_PATTERN` = aggressive, delta-neutral, passive, bullish, bearish | repo | Field names in section 6 avoid all of them. |
| V12 | Decision ids: D-38 is the last recorded; D-39..D-42 drafted; D-43 drafted by the ops spec | repo, project files | This spec drafts **D-44**. |
| V13 | Research numbers re-computed here: MinTRL(SR = 1.0, skew −0.8, excess kurtosis 6, weekly) = 162.7 weeks; required annualised SR for DSR ≥ 0.95 at T = 81 weeks = 1.48 (N = 1), 2.41 (N = 10), 2.70 (N = 30) under the research's `σ_SR = 0.50` | own computation | The research's power table is arithmetically right; its conclusion stands (9.6). |
| V14 | Research palette: `#56B4E9` 2.27:1 and `#E69F00` 2.22:1 on `#fffdf8`; 7.45 and 7.63 on `#1d1b18` | own WCAG computation | Fails SC 1.4.11 (3:1) on Paper. Not used. |

---

## 1. The research, analysed

### 1.1 What it argues

Five structural changes turn a gross, hourly, Saturday-rebalanced Q5/Q1 momentum ranking (0xArchive's) into something
that survives costs and small samples:

1. **Universe:** momentum lives in large, liquid coins; small and illiquid coins reverse. Restrict to Top-25 (Top-50
   with a liquidity warning); exclude Hyperps and HIP-3.
2. **Funding:** price momentum attracts leverage, so Q5 longs pay funding and Q1 shorts can pay too (negative funding)
   and get squeezed. Book funding, and tilt the score by smoothed funding (`λ = 0.25` prior).
3. **Leg weights:** capped inverse volatility (simplex projection, `w_cap` 0.25 / 0.15, vol floor), not uncapped
   inverse vol (one calm major swallows a five-name leg) and not covariance risk parity (noisy at N = 25–50).
4. **Governance:** about 81 weeks of data cannot confirm even SR = 1.0; pre-register, log every trial, use DSR and
   MinTRL, validate on a longer CEX sample first.
5. **UX:** colour-blind safe and verdict-free; four surfaces (dispersion strip, holdings and attribution, churn and
   timing luck, watchlist concentration).

### 1.2 Alpha ledger: every usable finding and where it lands

Evidence grade: **A** peer-reviewed or official documentation; **B** working paper or independent replication;
**C** vendor or platform research; **D** the research's own simulation or a secondary summary; **E** unverifiable
market commentary. Grade decides use: A–B may set a pre-registered prior; C–D only a hypothesis to measure; E is
context and never a number in code.

| # | Finding (research section) | Grade | Disposition | Lands in |
|---|---|---|---|---|
| A1 | Momentum in large/liquid coins, reversal in small/illiquid (VSE: +1.36 %/wk t = 2.33 large vs −3.91 %/wk t = −7.31 small; Cong et al. top 20 % vs bottom 80 %) (§1) | B | **Prior:** primary universe Top-25 by 30-day notional. Top-50 is a robustness trial, not a choice. | 3.1, 9.2 (M1, M1-T50) |
| A2 | Short-horizon reversal in the illiquid tail (same studies) | B | **Hypothesis H-REV** (separate campaign, own `N`, cost-gated: run only if the Top-50-to-Top-100 tail's modelled round-trip cost is below the gross effect measured on Binance) | 9.5 |
| A3 | Simple price momentum weakened after 2021; a "high-momentum" measure (close vs highest intraday high over h weeks) stayed stable (VSE) | B | **Display + hypothesis H-HIGH:** `px_to_high_28d` on monitoring pages (a measured distance, no band); one pre-registered trial in the campaign | 5.6, 6.2, 9.2 (M3) |
| A4 | CTREND (28 technical signals) subsumes momentum (Fieberg et al.) | B | **Not replicated** (28 inputs is a large `N` by construction). Named as a Step 8 discovery domain only | 11 |
| A5 | Arithmetic mean positive while compounded wealth shrinks; 5 of 21 portfolios liquidated at 2× (Ryu, RAPS) | A | **Rule:** report mean log return and ruin next to Sharpe; isolated margin and intrabar liquidation per leg (Step 5 d3); default gross 1.0× equity, not 2× | 8.8, 9.4 |
| A6 | Effect concentrated in the long leg of the largest coins; short leg carries jump risk (136 coins fell 5 days then +50 % on day 6) (Ryu) | A | **Trial M2:** Q5 long with Step 5's `btc_beta` hedge instead of a Q1 short. **Diagnostics:** leg attribution and short-leg jump count in every report | 8.9, 9.2 |
| A7 | Post-cost collapse: daily Top-5/Bottom-5 L/S paper SR 2.74–3.23 → −2.16 after 21 bps round trip + funding (Tradestaq) | B | **Rule:** every headline is net (costs + funding); gross is shown only beside net, never alone | 8.10, 10.3 |
| A8 | Adaptive re-optimisation overfits (AdaptiveTrend 2.41 → 1.34 → −0.76) | B | **Rule:** no re-optimisation, no 70/30 asymmetry, no trailing stops; fixed priors only | 9.1 |
| A9 | Lookback 1–4 weeks is the active window; 7d/14d (0xArchive), 21d (LTW) | A | **Priors:** 7d and 14d (parity), 14d primary; 21d display-only | 5.2, 9.2 |
| A10 | 1-day skip: no Hyperliquid ablation exists; skip helps against short-lived spikes at 14d/21d, costs information at 7d | D | **Prior:** skip 0 for 7d parity, skip 1 day for the 14d primary; the switch is a spec field, and changing it is a new trial | 5.2, 9.2 |
| A11 | Momentum crashes (Daniel–Moskowitz): short losers spike in rebounds; Oct 2025 long-liquidation cascade, Aug 2026 short squeeze | A (mechanism) / E (episodes) | **Diagnostic:** a fourth Step 6 regime axis "market state" (BTC trailing 90-day return sign × trailing 30-day return sign); crash episodes are not hard-coded | 9.4 |
| A12 | HL funding mechanics, hourly payment, cap, oracle-based payment | A | **Data + accounting** | 4.2, 8.8 |
| A13 | Q5 pays carry, Q1 drifts into negative funding (no HL dataset exists) | C/D | **Measure, don't assume:** per-leg funding paid, hourly, in every attribution | 8.10 |
| A14 | 0.03–0.05 %/8 h indicates heavily one-sided positioning (OneBullEx) | E | **Context only.** Monitoring shows funding APR with its distribution; no threshold, no label | 6.2 |
| A15 | Momentum + funding carry combined: SR 1.83, max DD −16.6 % vs momentum −38.8 %, carry SR 1.43 (Keel, vendor) | C | **Hypothesis:** the λ = 0.25 composite is trial M1; standalone carry is **H-CARRY** (separate campaign) | 9.2, 9.5 |
| A16 | 5-day funding smoothing (Unravel) | C | **Prior:** `funding_5d` = mean of the last 120 hourly rates | 5.4 |
| A17 | Capped inverse vol beats uncapped and ERC at N = 25–50 | B/D | **Prior:** capped inverse vol, `w_cap` 0.25 (Top-25) / 0.15 (Top-50), `σ_floor` | 8.5 |
| A18 | Beta mismatch: low-vol majors (BTC, BNB) dominate the short leg under inverse vol | D (from a 0xArchive snapshot) | **Diagnostic:** `beta_gap_btc` per decision; trial M2 hedges beta explicitly | 5.7, 8.9 |
| A19 | Vol targeting reacts late; overlay only | B | **Non-goal** for the factor (Step 9 already vol-targets sleeves) | 17 |
| A20 | Saturday 00:00 UTC is the most expensive hour (weekend BTC volume 16 %, spreads ×2.3; HL weekend p95 spread 18.5 → 40.9 bps, depth 33.9 %) | B/C | **Cost model:** weekend spread multiplier 2.0 and depth haircut in the ladder; parity trials keep Saturday so the cost of that choice is measured | 8.7 |
| A21 | Buy/hold spread (hysteresis) cuts costs without eroding the factor (Novy-Marx & Velikov) | A | **Prior:** 80/70–20/30 state machine | 8.3 |
| A22 | Rebalance timing luck (Hoffstein); the research's simulation: 7 offsets span SR −0.87..+0.84 | B (concept) / D (numbers) | **Prior:** 7 daily tranches; **diagnostic:** 7-offset band on every weekly trial | 8.4, 9.3 |
| A23 | Tranches alone don't cut turnover; a 1.5 % NAV portfolio dead zone does | D | **Prior:** dead zone `δ = 0.015` on netted weights | 8.6 |
| A24 | ALO saves 3 bps fee + half spread but suffers adverse selection; native TWAP shows ~10 bps less temporary and ~5 bps less permanent impact (arXiv 2606.15715) | B | **Cost model:** maker share is a ladder axis, not an assumption; TWAP figures are informational for Steps 10–11 TCA | 8.7, 12 |
| A25 | PSR, DSR, MinTRL; N = 72–100 grids need SR ≈ 3 | A | **Uses Step 6** (DSR with ONC `N_eff`); adds MinTRL and mean log return to the report | 9.6 |
| A26 | Delisted perps stay until the last hour; settlement at the delisting price | A | **Data + engine rule** | 4.4, 8.9 |
| A27 | Exclude Hyperps; separate HIP-3 | A | **Eligibility rule** | 3.1 |
| A28 | 60-day age gate plus prior-month volume | A (0xArchive method) | **Eligibility rule** | 3.1 |
| A29 | Validate on 2020–2026 Binance/Bybit first, keep Hyperliquid as frozen transfer test; 80 % sub-universe draws; outlier exclusion (HYPE) | B | **Protocol:** two-stage campaign (9.3) | 9.3 |
| A30 | Dispersion strip (score IQR, 180-day percentile), holdings + net attribution, churn + timing luck, watchlist concentration (research §5) | design | **Research route panels** (10); the monitoring tier gets only the dispersion `distribution` block (no percentile verdict) | 6.2, 10 |
| A31 | Market context: HL volume, OI, HIP-3 share of OI (Castle Labs, 13-12-26) | C | Context only | — |

### 1.3 Corrected

| # | The research says | The facts | This spec |
|---|---|---|---|
| MC-1 | Repo inaccessible; D-2, D-3, BANNED_COPY_RE and the steps "must be verified" | Read on `main` `5d4b4b7` (table above) | Mapping corrected throughout |
| MC-2 | `/screener` becomes the factor terminal | D-2 monitoring page; also `/screener` is the 30-coin watchlist, not the factor universe | Research route `/research/momentum`; monitoring gets data only |
| MC-3 | Hourly history since 24-05-2025 | Free API: last 5,000 candles; 0xArchive paid | 4h signal grid (≈ 2.3 years), 1h forward capture, 1d full history |
| MC-4 | DSR on weekly returns with a fixed `σ_SR = 0.50` | Step 6 uses daily return vectors, `V` from ONC clusters with the `1/(T−1)` floor | Step 6's DSR; the research's `σ_SR = 0.50` table is shown as an illustration only |
| MC-5 | Q5 `#56B4E9`, Q1 `#E69F00`, peak churn `#D55E00` | 2.27, 2.22 and 3.80:1 on Paper; site tokens are locked | Section tokens `--pt-ink-long`, `--pt-ink-short`; churn by shape + text |
| MC-6 | "Passive Post-Only (FACE)" | "FACE" is a translation artefact of ALO (add-liquidity-only); `passive` is a banned label word | "maker (post-only, ALO)" |
| MC-7 | Hysteresis states ENTER / HOLD-BUF / EXIT on the screener | A state is a computed trading label: D-2 forbids it on monitoring pages | States appear on the research route only |
| MC-8 | Watchlist "4 of 6 tickers in Q5" card on the screener | A quintile count is a ranking: D-2 | Research route only (10.6) |
| MC-9 | 14:00 UTC tranche | Off the 4h grid | 17:00 UTC decision on the 16:00 bar close Q3 |
| MC-10 | Weekend breakout and squeeze episodes (Binance Square, Bitsgap) as evidence | Secondary summaries, grade E | Context only, no parameter |
| MC-11 | "Our Monte Carlo": turnover −15.8 %, cost 28.03 % → 2.15 %/yr, timing-luck band 1.71 → 0.97 → 0 | No code, seed or cost inputs published | Hypotheses H-COST-1..3, measured by the Step 5 replay on real data (9.3) |
| MC-12 | Funding-adjusted score always active when `λ ≠ 0`; ranks over the whole eligible set | Quintiles must be formed inside the selected universe (Top-25 / Top-50) | Ranks and z-scores are computed within the universe at each decision (5.5) |

### 1.4 Defects in the research's reference code (section 6.2)

The code is a sketch, not a reference. PLAN must not copy it. Defects found:

| # | Defect | Effect | Fix here |
|---|---|---|---|
| RD-1 | `shift(n)` and `rolling_*(n)` over rows, with no grid reindex | A missing bar silently stretches the window across a gap | Step 2 M1/M5: reindex to the full grid first; a window spanning a gap is null (5.0) |
| RD-2 | `pl.only()`, `only(vols)`, `np.in`, `my_trl`, `polaras`, `numpy as e.g.` | Translation artefacts; does not run | Not used |
| RD-3 | `volume_24h_usd.rolling_sum(720)` sums 720 overlapping 24 h rolling volumes | Eligibility and Top-N ranking on a meaningless quantity | Notional from closed bars: `Σ volume_base × close` per UTC day, 30-day mean (5.3) |
| RD-4 | `pct_rank` and quintiles over all eligible perps, then `in_top25` as a flag | Top-25 baskets drawn from all-universe quintiles | Rank inside the selected universe (MC-12) |
| RD-5 | `capped_inv_vol_weights` returns `1/k` when `k · w_cap < 1` | Violates its own `max(w) ≤ w_cap` CI rule (e.g. k = 3, cap 0.25 ⇒ 0.333) | `w_cap_eff = max(w_cap, 1/k)`, recorded as `cap-relaxed` (8.5) |
| RD-6 | Vol floor 0.002 hourly in the score, `1e-6` in weights | Two floors for one quantity | One `σ_floor` per grid (5.3) |
| RD-7 | `z_carry` on raw APR including Hyperps / HIP-3 if `include_hip3` | Funding regimes of HIP-3 distort the cross-section | HIP-3 is a separate universe, never mixed (3.1) |
| RD-8 | `cum_funding_lb` = rolling sum of rates over rows | Same gap problem as RD-1; also mixes the 3/day pre-2023-06-08 schedule | Funding on its own hourly grid, `r_h = rate/Δ` spreading (Step 5 d2) |
| RD-9 | DSR from weekly returns with `trial_sr_std_ann = 0.5` | Assumed dispersion, not measured | Step 6 (MC-4) |
| RD-10 | `apply_deadband` on per-tranche weights | Dead zone must apply to the netted portfolio weight | Netted (8.6) |
| RD-11 | No liquidation, no delisting settlement in the code despite the text | Survivorship and ruin hidden | Step 5 d3 + 8.9 |

---

## 2. Placement: three tiers and the D-2 line

```
                       ┌──────────────── Step 1 lake (MF-1: HL all-perp bars, funding, hourly ctx; Binance USD-M) ─┐
 bar_store (existing) ─┤                                                                                          │
   │                   └──────────────┬───────────────────────────────────────────────────────────────────────────┘
   │                                  │ as_of (causal)
   ▼                                  ▼
 MONITORING (D-2)              RESEARCH (D-40 + D-44)                                  EXECUTION
 api/analytics/momentum/       Step 2 xs feature ops (MF-3)                            none (D-42 = BTC/ETH,
   trailing.py (MF-2)            → Step 5 kind xs_factor (MF-4)                         long-only); section 12
 /pair-trading Screen            → Step 6 trials, campaign, DSR/MinTRL (MF-5)
   group 5 "Trailing returns"    → /research/momentum (MF-6)
 /equities panel                 → Step 7 leaves / Step 8 discovery (MF-7)
 values, distributions,        quintiles, baskets, hysteresis states, weights,
 share_below; no labels        attribution, churn, timing luck, governance strip
```

Rules:
- **T-1.** Monitoring modules never import research modules (the D-40 guard "no monitoring-page module imports
  research/backtest modules" covers `api/analytics/momentum/` by adding it to the monitoring set).
- **T-2.** The monitoring tier computes from `bar_store` bars and (once MF-1 is live) lake funding through
  `catalog_store.as_of`; it never reads `experiments.sqlite3`, trial results or factor weights.
- **T-3.** The research tier reads only through Step 1's causal readers in `mysite-research-worker`; `mysite-api`
  validates, enqueues and reads results (Step 6 pattern).
- **T-4.** Nothing in either tier places an order, writes a rule set or feeds the D-33 hand-over or the D-34 direction
  engine.

---

## 3. Universes

### 3.1 Crypto factor universe (research tier): Hyperliquid core perps, point-in-time

At each decision instant `t` (knowledge `≤ t`):

| Rule | Definition | Source |
|---|---|---|
| U1 listed | Name present in the default-DEX `metaAndAssetCtxs` universe at the last daily capture `≤ t` and `listed = 1`, or (before lake go-live) a closed 4h bar exists for `t − 4h` and the name's last bar is later than `t` **in the archived candle set** `[SPIKE: candleSnapshot still serves delisted names]` | Step 1 b4; MF-1 bars |
| U2 not delisted | Not delisted at `t`; a name delisted inside a holding period stays held until settlement (8.9) | b4 `listed`, `absent` |
| U3 age | `days_listed(t) ≥ 60`, where `days_listed` counts from the first closed 1d bar | MF-1 1d bars |
| U4 activity | 30-day mean daily notional `> 0` with ≥ 24 of the last 30 days having a closed 1d bar | 5.3 |
| U5 no Hyperp | Not a Hyperp at `t` `[SPIKE: identification. Candidates: a meta field, an oracle-source flag, or HL's published list; fallback: an owner-curated `hyperps.json` with dated entries, like the D-30 keyword file]` | MF-0 |
| U6 not HIP-3 | Default DEX only; HIP-3 DEXes are separate universes (3.3) | b4 (default DEX) |
| U7 size | `in_top25` / `in_top50`: rank by 30-day mean daily notional among U1–U6 names, ties by name | 5.3 |

The 0xArchive-parity trials (M0) use U1–U6 without U7 ("every eligible core perp"), exactly as V6.

### 3.2 Pair Trading universe (monitoring tier)

"All coins in the universe" = `pair_trading.universe.load(today).coins` (69 on 22-12-26, V7; no longer limited to coins listed on Binance, Bybit or Hyperliquid), in the section's own order
(market-cap position), never re-filtered. Per coin the monitoring tier uses the coin's **primary verified bar series**
from `bar_store` (source order V8) for returns and volatility, and, for funding columns only, the Hyperliquid perp that
`pair_trading/identity.py` already verified for that coin `[SYNCED 22-12-26]`. A coin without a verified HL perp shows
the closed code `no-hl-perp` in funding columns; its return columns are unaffected.

Overlap with 3.1 is reported, not forced: the coin drawer (6.3) states "Hyperliquid perp: KPEPE, 30-day mean daily
notional $41.2 M on 14-12-26" (illustrative) as a number with its date, never "Top-25", a rank or a quintile.

### 3.3 Equities (monitoring tier now, research tier later)

The equities list (`equities_store.load_tickers()`, ≤ 30). Price source as `/equities` selects it today
(`equities_prices`), so both views print the same close. Funding columns only for tickers with an active `xyz:<T>`
HIP-3 perp (`equities_hyperliquid`), else `no-perp-funding`. LSE and ECB series are spot/reference: funding columns
show `spot-instrument`. Research tier: the `xyz` DEX is its own universe (U6); a HIP-3 equity campaign waits until
MinTRL is reachable (9.6) and needs `fee-known` per market (V2).

### 3.4 Validation venue universe (research tier only): Binance USD-M perpetuals

USDT-margined perpetuals, 2020-01-01 to the Hyperliquid freeze date, same U2–U4 and U7 rules on Binance data,
`[SPIKE: delisted symbols' klines and funding still served by symbol; if not, the sample is flagged
survivorship-incomplete and the stage-1 result is reported with that badge]`. Stablecoin-vs-stablecoin and index
contracts excluded by the attention universe's stablecoin and wrapped lists (`attention_universe.json`).

---

## 4. Data (MF-1): Step 1 addendum A3 `[STEP-1 SYNC]`

All lake writes stay in Step 1 (Step 5 Q2 = A). MF-1 adds four datasets to the Step 1 spec as addendum A3, with the
same write rules W1–W6, read rules and canary. New provider calls live in new `*_adapter.py` modules (Invariant 3).

### 4.1 Datasets

| Dataset (supervisor id) | Adapter | Cadence | Series (Step 1 grammar) | Class |
|---|---|---|---|---|
| `lake_hl_perp_bars` | `api/data/hl_perp_bars_adapter.py` | every 4 h at :01 (4h, then 1h, 4-hour windows), daily 00:30 (1d) | `ohlcv:hyperliquid-perp-all:<name>:{1h,4h,1d}:{open,high,low,close,volume}` for every U1 name incl. delisted (`volume` = HL candle base volume, the b2 field name) | `raw_exchange` |
| `lake_hl_funding_all` | `api/data/hl_funding_all_adapter.py` | every 4 h, right after the 4h bars | `funding:hyperliquid-perp-all:<name>:1h:rate` (see 4.2) | `raw_exchange` |
| `lake_hl_ctx_hourly` | `api/data/hl_ctx_hourly_adapter.py` | hourly at :03 (one `metaAndAssetCtxs` call per DEX) | `perp:hyperliquid-ctx:<name>:1h:{impact_spread_bps,open_interest_usd,premium,oracle_px,mark_px,funding_pred,max_leverage}` | `immutable_snapshot` |
| `lake_xv_binance_usdm` | `api/data/binance_usdm_xv_adapter.py` | daily 00:20 | `ohlcv:binance-usdm:<SYM>:1d:{open,high,low,close,volume_quote,volume,taker_buy_volume}` (the last two for Step V, 23-12-26), `funding:binance-usdm:<SYM>:8h:rate` | `raw_exchange` |

**Series ownership (one series, one dataset).** b2's `lake_ohlcv_mirror` keeps `ohlcv:hyperliquid-perp:*` for the
screener tickers; b5 keeps `funding:{hyperliquid,binance,bybit}:<COIN>:-:rate` and `perp:hyperliquid:<COIN>:*`. MF
datasets use the distinct source ids `hyperliquid-perp-all`, `hyperliquid-ctx`, `binance-usdm` (and
`hyperliquid-xyz-all` for HIP-3), so no series id is written by two datasets and `first_live_mirror` / `series_gaps`
stay per owner. `normalize_instrument` maps every one of them to the same Hyperliquid universe name, so joins work.
A CI test asserts BTC and ETH agree across b2/b5 and MF series where both exist (closes exactly; funding hour by
hour).

HIP-3: the same three HL datasets run for the `xyz` DEX, restricted to names on the equities list (≤ 30), with
`source_id = hyperliquid-xyz-all` / `hyperliquid-xyz-ctx`; `normalize_instrument` maps `xyz:AAPL` to instrument
`xyz.AAPL` (Step 1 forbids `:` in instruments) `[STEP-1 SYNC]`.

`8h` interval: the Binance funding series needs `8h` added to Step 1's `series_id` regex, the registry's `interval`
set and `bar_step` (`[STEP-1 SYNC]`, amendment A3-7), with `event_ts_utc` = the period open and `exchange_close`
knowledge = period close + Step 1's 60 s.

Raw responses are archived write-once (`archive/<dataset>/<YYYY>/<YYYY-MM-DD>/<HH>.json.gz` + `.sha256.json`, via
`cache._atomic_write_bytes`), the b4 pattern, so the lake can be rebuilt from archives.

**MF-1a as built (21-12-26, PR #338, `api/data/hl_archive.py`).** Archives are gzip JSON Lines, one response per line: `archive/<dataset>/<YYYY>/<YYYY-MM-DD>/<HH>[.<n>].jsonl.gz` + `.sha256.json` (write-once; `.<n>` when a second run lands in the same hour). Per-key cursors live in `state/hl_archive/<dataset>.json` and move only after the file is on disk. Forward runs fetch from the cursor, so an outage shorter than the 5,000-candle window heals itself. Funding forward capture starts 7 days back; the full funding backfill since 2023 moves to MF-1b (still fetchable later). `lake_hl_ctx_hourly` skips the heavy-job lock and memory gate (section 15): one small call per DEX, and a missed hour is lost.

### 4.2 Funding as an hourly-interval series

Step 1 b5 mirrors BTC/ETH funding as event series (`interval '-'`), for which `availability='exchange_close'` raises.
A score that uses funding needs a causal knowledge time, so MF-1 registers all-perp funding as **hourly-interval**
series: `event_ts_utc` = the hour **opening** the funding period `(h − 1h, h]`, value = the paid hourly rate. Under
Step 1 read rule 4, a `backfill` row is then known at `h + 60 s`; a live row at its commit time. Consequences:
- Pre-2023-06-08 events (3 per day) are spread to hours with `r_h = rate / Δ` (Δ from event spacing, Step 5 d2),
  flagged `quality_flag = 'backfill'`; the spread hour ranges are listed in `ingest_runs.meta_json.spread_ranges`, so
  they stay distinguishable from genuinely hourly backfill.
- An archived rate with `|r| > 0.005` raises `FundingIntegrityError` (V1).
- Step 5 keeps reading the b5 `'-'` series for BTC/ETH outcome funding; MF-4 reads the `1h` series for all names
  (4.1 ownership test).

### 4.3 Backfill and depth

| Series | Backfill depth (free API) | Forward |
|---|---|---|
| 1d bars | full history per name (≤ 5,000 days) | daily |
| 4h bars | last 5,000 candles ≈ 833 days (≈ September 2024 from today) | every 4 h |
| 1h bars | last 5,000 ≈ 208 days | every 4 h; history beyond 208 days exists only from capture start |
| funding 1h | full history, paginated (V4) | every 4 h |
| ctx hourly (impact spread, OI, premium, max leverage) | **none** (snapshot endpoint) | hourly; before capture start the cost model uses the spread prior (8.7) |
| Binance USD-M 1d + funding | 2020-01-01 onward (`[SPIKE]` REST vs `data.binance.vision` bulk files, which keep delisted symbols) | daily |

Because 4h bars slide out of the window at 6 bars a day, and 1h bars and hourly contexts **cannot be re-fetched
later**, North Star Invariant 5 applies. MF-1 therefore splits:
- **MF-1a (archive-only, before the lake):** on day one a one-off candle backfill (1d, 4h, 1h for every name incl.
  delisted ones the endpoint still serves) is archived, then the three HL adapters keep writing only the raw archive
  (4.1) under the existing supervisor: no lake, no page. This stores data no page shows yet, which the North Star
  data choice "nothing stored that no page shows" would forbid; the owner approved it as an early application of D-39
  (Q6 = A, 14-12-26; D-39 approved 21-12-26).
- **MF-1b (lake):** with Step 1 live, the lake jobs ingest from the archives first. **Every archive-sourced row is
  written with `quality_flag = 'backfill'`** and lies before the dataset's `first_live_mirror` (set at the first
  lake-live fetch), so Step 1 read rule 4 (`availability='exchange_close'`) makes it signal-usable at bar close + 60 s.
  Live rows that follow get commit-time knowledge (W4). `immutable_snapshot` contexts from the archive serve
  **outcome reads only** (costs, margin tiers), never signals (Step 5 d0).

### 4.4 Delisting and settlement

- U1/U2 come from b4 (`listed`, `absent`) after go-live; before it, from the archived candle set: the last closed bar
  defines `last_bar_ts`, and `delisted_by(t)` is true when `t > last_bar_ts + 1 day` and the name is absent or
  `isDelisted` in the first b4 capture `[SPIKE]`.
- Settlement price: the research cites settlement at the contract TWAP; `[SPIKE: confirm from HL docs which price
  closes positions at delisting and whether it is retrievable afterwards]`. Until confirmed the engine settles at the
  **last closed 1h (else 4h) bar close** and flags `settlement-proxy` per affected trial; a ladder cell re-settles at
  ±(one day's realised range) to bound the effect.
- If MF-0 finds that `candleSnapshot` does not serve delisted names, the Hyperliquid history before the day-one candle
  backfill (4.3) is survivorship-incomplete: stage-2 reports carry the `survivorship-incomplete` badge, as Binance
  stage 1 does (3.4), until the archive covers the evaluation window.

### 4.5 Storage (estimated; Step 1 is not built, so no measured row cost exists)

Forward rows per year: bars ≈ 230 names × (24 + 6 + 1) × 5 fields ≈ 13.0 M; funding ≈ 2.0 M; contexts ≈ 230 × 24 × 7
≈ 14.1 M, less after W2 change-only writes. One-off backfill ≈ 20 M HL rows + ≈ 6 M Binance rows. Assuming
≈ 30 bytes per row in compressed Parquet plus catalog overhead (to be measured in Step 1's G-gates), that is
**≈ 0.9 GB/year forward and ≈ 0.8 GB once**. Step 1's ≤ 1 GB/year estimate is raised to **≤ 2 GB/year plus
≤ 1 GB one-off**; the `lake_maintenance` warning stays at 5 GB `[STEP-1 SYNC]`. AC-MF-7 replaces the estimate with
a measurement before MF-4 PLAN.

### 4.6 Rate budget (shared IP limit 1,200 weight/min, V5)

- One token bucket for all Hyperliquid info calls made by MF adapters: **300 weight/min** (25 %), Q6;
  existing collectors keep their own pacing. A 429 halves the bucket for 10 minutes and is logged, never retried in a
  loop.
- Forward load: hourly fetching would cost ≈ 80 weight/min per series (230 calls × weight 21 per hour). Instead 4h
  bars, funding and 1h bars are fetched **every 4 hours** with 4-hour windows (weight 21 per call): each series is a
  4,830-weight burst, **≈ 16 minutes at 300/min**. Order after each 4h close: 4h bars (done ≈ :17), funding
  (≈ :33), 1h bars (≈ :49, outcome use only). Plus 1d bars ≈ 3/min and contexts < 1/min. Average ≈ 65 weight/min.
- The decision instant allows for this: the 16:00 bar and the funding through 16:00 are committed by ≈ 16:35, and
  decisions run at **17:00 UTC** (5.1). A name whose inputs are not known at `t_k` is excluded for that decision
  (`excluded-not-yet-known`), counted per report; AC-MF-35 bounds the share.
- Backfill (one-off): candles 230 × (104 + 104 + 42) ≈ 58 k weight; funding since 2023 ≈ 230 × 62 calls × 45
  ≈ 642 k; total ≈ 700 k weight. With the forward load taking ≈ 65 of the 300/min, ≈ 235/min is left: **≈ 50 hours**,
  resumable by cursor (`ingest_runs.meta_json.backfill_cursor`), run in a nightly window 00:30–07:30 local, so about
  **7 nights** (about 3 at 600/min, owner choice). The candle part (≈ 4 hours) runs first, on day one (4.3).
- Binance USD-M: public `fapi` endpoints (or bulk files), weight well under 5 % of its limit; daily.

---

## 5. Definitions (exact)

### 5.0 Grid and gap rules

Step 2 M1–M7 apply unchanged and are read strictly: reindex to the full grid before any window; no fill; **any
quantity whose window contains a missing grid position is null** (returns included, not only their endpoints); null in
⇒ null out; float64; prefix invariance; determinism. Grid `g ∈ {4h, 1d}` for the research tier; `1h` and `1d` for the
monitoring tier. `n_g` = bars per day (6 for 4h, 24 for 1h, 1 for 1d). `close_t` is the close of the last
**completed and known** bar at or before `t`.

### 5.1 Decision instants, fills and tranches (research tier)

- **Daily tranches:** decision `t_k` = every day at **17:00 UTC** (Q3). The signal uses bars closed at or
  before 16:00 (the 12:00–16:00 4h bar is the last), known by `t_k` (4.6). Fills start at the first bar opening at
  or after `t_k` on the finest grid with data: the 17:00 1h bar where 1h bars exist (forward from capture start, and
  ≈ 208 days back), else the 20:00 4h bar, flagged `fill-4h` with its count per trial.
- **Weekly parity (M0):** decision Saturday **01:00 UTC** on bars closed at or before 00:00, matching 0xArchive's
  "rebalanced 00:00, live from 01:00"; fills at the 01:00 1h bar, else the 04:00 4h bar (`fill-4h`).
- **Stage 1 (Binance, 1d grid):** decision 01:00 UTC on the 1d bar closed at 00:00; fill at the next 1d open
  (00:00 the following day), flagged `fill-1d`.
- Tranche `j = day_index(t_k) mod 7`; tranche `j` rebalances on its weekday.
- Step 5 R6 (`clock-before-availability`) holds by construction: every input row used at `t_k` has knowledge `≤ t_k`.

### 5.2 Returns

- Price return over lookback `L` days with skip `s` days: `ret_{L,s}(t) = close(t − s) / close(t − s − L) − 1`, both
  endpoints on the grid; null if either is null.
- Log return `lr_{L,s} = ln(1 + ret_{L,s})`.
- Monitoring windows: `L ∈ {7, 14, 21}`, `s = 0`, plus `ret_14d_skip1d` (`L = 14, s = 1`). Equities add
  `ret_1m, ret_3m, ret_6m` (21, 63, 126 trading days on cash-session series; 30, 91, 182 calendar days on continuous
  `xyz` series) and `ret_12m_skip1m` (252−21 trading / 365−30 calendar days), the Jegadeesh–Titman form, labelled in
  the payload with their own window and basis.
- Research: `L ∈ {7, 14}` (registered), `s ∈ {0, 1}`.

### 5.3 Volatility, notional and floors

- `vol_30d(t)` = sample std (ddof 1) of the grid's log returns over the last `30·n_g` positions, coverage ≥ 80 %
  else null; annualised for display as `× √(365·n_g)`.
- `σ_floor` = the 5th percentile of `vol_30d` across the universe at `t` (cross-sectional, so it moves with the
  market), never below `1e-4` per bar. One floor per grid (RD-6).
- Daily notional `N_d = Σ_{bars in day d} volume_base × close` (HL candles report base volume `[SPIKE]`);
  `notional_30d(t)` = mean of the last 30 closed days, ≥ 24 present (U4).

### 5.4 Funding

- `funding_paid_{L,s}(t) = Σ r_h` over hours in `(t − s − L, t − s]`, long's perspective (positive = longs paid).
  Coverage 100 % of hours else null (a partial sum would understate carry).
- `funding_5d(t)` = mean of the last 120 hourly rates (all 120 present, 5.0), annualised `× 8760` as
  `funding_5d_apr`. On Binance (stage 1) the 15 8-hourly events of the window are spread `r_h = rate / 8` first, so
  the same definition applies.
- Display only: `ret_net_{L,s} = (1 + ret_{L,s}) · (1 − funding_paid_{L,s}) − 1`, computed on the **HL perp close**
  (`ohlcv:hyperliquid-perp-all`), never on a spot series. The research score does not use `ret_net`; it uses
  `z(funding_5d)` (5.5).

### 5.5 Cross-sectional score, rank and quintile (research tier only)

Within the selected universe `U(t)` with `n(t) = |U(t)|`:
- `score_raw_i = ret_{L,s,i} / max(vol_30d_i · √(L·n_g), σ_floor · √(L·n_g))` (return per unit of lookback-scaled
  vol; the √L scaling only changes units, not order, and makes values comparable across `L`).
- Winsorised cross-sectional z: `z(x)_i = clip((x_i − mean_U x) / max(sd_U x, 1e-12), −3.5, 3.5)` (ddof 1).
- `score_i = z(score_raw)_i − λ · z(funding_5d)_i`, `λ ∈ {0, 0.25}`; with `λ = 0` the score is `score_raw` itself
  (parity), never its z.
- `pct_rank_i = (rank_avg(score)_i − 1) / (n − 1)`, `n ≥ 10` else the decision is `universe-too-small` (flat).
- `quintile_i = min(5, 1 + ⌊5 · pct_rank_i⌋)` (so `pct_rank = 1` is Q5).
- A name with a null input at `t` is not in `U(t)` for that decision (counted as `excluded-null-input`).

### 5.6 Distance to the recent high (A3)

`px_to_high_{D}(t) = close(t) / max(high over the last D days of closed bars) − 1` (≤ 0), `D = 28` (display, crypto),
`D = 252` trading / 365 calendar days (equities, the 52-week-high form). Coverage 90 % else null.

### 5.7 Beta and dispersion

- `beta_btc_i` = the Pair Trading co-movement definition (`co_movement.py`, daily log returns, 90 days)
  `[SYNCED 22-12-26]`; `beta_gap_btc = Σ_long w_i β_i − Σ_short w_i β_i`.
- Dispersion at `t`: `{min, q25, median, q75, max, n}` of `score_raw` over `U(t)` (research) or of `ret_per_vol_14d`
  over the displayed list (monitoring, the PT-UI `distribution` block), plus `iqr = q75 − q25`.

---

## 6. Monitoring tier (MF-2): "Trailing returns" on Pair Trading and `/equities`

### 6.1 Module

`api/analytics/momentum/trailing.py` (pure functions over a bar frame and an optional funding frame) and
`api/models/momentum.py` (shared field models). No provider call, no lake write, no `experiments.sqlite3`. Inline in
`mysite-api`; bar-reading routes stay sync `def` (PT U-C8).

### 6.2 Fields (per coin or ticker)

| Field | Definition | Unit / format | Closed codes |
|---|---|---|---|
| `ret_7d`, `ret_14d`, `ret_21d` | 5.2, `s = 0`, on 1h bars (exact hours) | % (2 dp) | `insufficient-history`, `gap-in-window` |
| `ret_14d_skip1d` | 5.2, `L = 14, s = 1` | % | same |
| `vol_30d_ann` | 5.3 on 1h bars | % (1 dp) | `insufficient-history` |
| `ret_per_vol_14d` | `ret_14d / (vol_30d · √(14·24))` | "σ" (2 dp), header "14 d return per 30 d vol" | inherits |
| `px_to_high_28d` | 5.6 | % | `insufficient-history` |
| `funding_paid_14d` | 5.4 (long's perspective) | % (3 dp), "paid by longs" in the header tooltip | `no-hl-perp`, `no-perp-funding`, `spot-instrument`, `funding-not-collected-yet` (before MF-1b), `gap-in-window` |
| `ret_net_14d` | 5.4, on the Hyperliquid perp close (not the CoinGecko spot close) | % | inherits both; `no-hl-perp` |
| `funding_5d_apr` | 5.4 | % APR (1 dp) | as `funding_paid_14d` |
| Equities only: `ret_1m`, `ret_3m`, `ret_6m`, `ret_12m_skip1m`, `px_to_high_52w` | 5.2, 5.6 on 1d bars, cash-session or continuous basis as served | % | `insufficient-history`, `basis-reference-daily` (ECB) |

Every column carries its window, `first_bar_ts`, bars used / expected, and its `distribution` block
`{min, q25, median, q75, max, n}` across the list (PT-UI 6.4 `RangeTrack`). `share_below` for `ret_per_vol_14d` uses
the coin's own daily values over the past 365 days ("71 % of this coin's daily values in the past 365 days were
lower", with "of 365 daily values"); fewer than 180 ⇒ `distribution_short_history` (the PT-UI code). No band, no
colour by value, no ordering by default (the table keeps universe order; the user may sort a column; no rank number
is printed, PT P1).

### 6.3 Where it shows

- **Pair Trading Screen, column group 5 "Trailing returns"** (key `5`, PT-UI 7.1 groups 1–4 unchanged): the fields
  above; the scatter panel may plot any two of them (Python serves values; no fitted line).
- **Coin drawer** (PT-UI 7.6): one compact block with the same fields and a 90-day sparkline of daily
  `ret_14d` (no threshold line), plus the HL-perp fact line from 3.2.
- **`/equities`:** a "Trailing returns" panel below the board, one row per ticker, the equity windows first, then the
  crypto-style 7/14/21 d, then funding for `xyz` tickers. Mounts `<ChartStatus />` for its sparkline column; the page
  keeps `<FreshnessStrip />`.
- **Not on `/screener`.** The 30-coin screener already shows gain chips per timeframe; adding a second returns table
  there duplicates the Screen. Decided: it is not built.

### 6.4 Endpoints

- `GET /api/pair-trading/screen/returns` (existing router `routers/pair_trading/screen.py`, a sub-route like `/screen/pairs`; `/screen` has no parameter `group` on main;
  the response holds `returns_rows` and the `distribution` block; no new router, PT U-C9).
- `GET /api/equities/trailing-returns` (existing `routers/equities.py`, registered domain unchanged).
- Both carry `as_of` (last completed bar), per-field coverage, and `funding_source` ("Hyperliquid funding history,
  collected by this site from <date>").

### 6.5 Words and gates

- Field names and enum values pass `FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS`, plus a new `MOMENTUM_WORDS`
  matched as **whole words** (regex `\b…\b`, case-insensitive), unlike the substring lists, so "hot" never hits
  "snapshot": `momentum, trend, trending, winner, winners, loser, losers, quintile, basket, overbought, oversold,
  squeeze, crowded, hot, cold, breakout, accelerating, underperform, underperforming, guaranteed, crash, strength`.
  Applied to the returns models and endpoints (payload level).
- Models join `SECTION_MODELS`; seeded requests join `SEEDED_REQUESTS` in `no_verdict.py` (the file's own
  "each phase adds its own lists" rule).
- Web: a copy test asserts the rendered group and drawer block contain no `MOMENTUM_WORDS` term; the group title is
  "Trailing returns".
- **Owner-visible equivalence (validator F8).** `ret_per_vol_14d` with a user sort orders coins the way the research's
  raw score (λ = 0, skip 0) does. D-44 names this explicitly: the number is shown as data with no rank, quintile,
  band or default order, and the owner accepts the equivalence (Q9; option B drops the column).

### 6.6 Cost

Per request, as an upper estimate (69 coins on 22-12-26): about 74 coins × (21 + 30 days) × 24 ≈ 90 k 1h bars for the window columns, plus ≈ 74 × 365 daily bars
(1d `bar_store` series) for `share_below`, plus HL perp 1h closes and funding for `ret_net` (lake `as_of`, ≈ 74 ×
14 × 24 × 2 values). Cached per completed hour (key: universe snapshot date + last bar ts). Budget: **p95 ≤ 250 ms
warm, ≤ 1.5 s cold, peak RSS increase ≤ 60 MB** in `mysite-api` (the 8 GB PC rule, section 15). Equities: ≤ 30 × 500
daily bars, negligible.

---

## 7. Cross-sectional feature ops (MF-3): Step 2 addendum `[STEP-2 SYNC]`

Step 2's feature ops are single-series. A factor needs ops that look across instruments **at the same instant**, which
keep causality if every input is causal. MF-3 adds a fourth `op_class`, **`xs_feature`**, and a `panel_pipeline`
with a fixed stage order:

| Stage | Content | Rule |
|---|---|---|
| 0 derive | `daily_notional` (Σ `volume × close` over the day's 4h bars, all 6 required, else null) and its 30-day mean; output on the **1d grid**, a new `op_class = derive` (causal, prefix-invariant, output grid declared in the spec, never on the input grid) | M1–M7; a 1d value is known when its last 4h bar is |
| 1 per-instrument features | `simple_return(L, s)`, `log_return(L, s)`, `rolling_std_logret(w)`, `rolling_sum(w)`, `rolling_mean(w)`, `rolling_max(w)`, `px_to_high(D)` as plain `feature` ops under `causal/` | `log_return(L = 1, s = 0)` reproduces Step 5's op bit for bit; it is version 2 of the same op, not a second op |
| 2 masks | eligibility mask U1–U6 (3.1) from universe and age series, then the size mask U7 = `xs_rank_within(daily_notional_30d, eligible) ≤ N` | the size rank is an `xs_feature` like the others |
| 3 cross-section | `xs_floor_pct(p=5)`, `xs_zscore_winsor(clip=3.5)`, `xs_pct_rank(method=average)`, `xs_quantile_bin(q=5)`, all computed **within the stage-2 mask** | output null outside `U(t)` |

| Rule | Content |
|---|---|
| Causality | Output at `t` depends only on panel row `t` and the masks at `t`; the canary is extended with a **panel test**: perturb any row with `event_ts > t₀` for any instrument ⇒ outputs at `≤ t₀` bit-identical |
| Registry | One registry (`TRANSFORMS`); `feature_pipeline` accepts `feature` only (unchanged); `panel_pipeline` accepts `derive`, `feature`, `xs_feature` in the stage order above; `diagnostic` stays barred |
| Guards | S2-G10 extended: `xs_feature` and `derive` modules under `causal/xs/` and `causal/derive/`, import nothing from `retrospective/` |

Names containing `rank`/`score` live only in `api/analytics/transforms/` and research models, never in monitoring
payloads (the D-40 boundary; PT U-C3 already keeps `pct_rank` out of the section).

---

## 8. Factor engine (MF-4): Step 5 addendum `[STEP-5 SYNC]`

### 8.1 Spec

`BacktestSpec.kind` gains `xs_factor` (Step 5's "no parameter grid or sweep API" stays: one job = one spec). Fields
(all required unless a default is given):

```
xs_factor:
  universe: {venue: hyperliquid-perp | binance-usdm, dex: default, size: all | top25 | top50,
             exclude_hyperps: true, min_age_days: 60}
  grid: 4h | 1d                       # signal grid
  measure: ret | px_to_high_28d       # no default
  lookback_days: 7 | 14               # no default (V6); null with px_to_high_28d
  skip_days: 0 | 1                    # no default; null with px_to_high_28d
  lambda_carry: 0 | 0.25              # no default
  construction: {long: q5 | none, short: q1 | none, hedge: none | btc_beta}
  weights: inv_vol_uncapped | inv_vol_capped   # capped: w_cap = 0.25 (top25) | 0.15 (top50 or all)
  rebalance: {mode: weekly_saturday | tranches_7, time_utc: "01:00" | "17:00"}
  hysteresis: none | {enter_long: 0.80, keep_long: 0.70, enter_short: 0.20, keep_short: 0.30}
  dead_zone: 0 | 0.015
  gross_exposure: 1.0                 # total gross / equity (long 0.5 + short 0.5)
  leverage_per_leg: 2                 # isolated; margin = notional / L
  costs: Step 5 ladder + 8.7 extensions
  period, ingest_cutoff, initial_equity_usdc   # Step 5
```

Allowed values are a closed grid; anything else is a 400 at `spec.validate()` (no trial, Step 6 file-drawer rule 1).
`(universe, grid, measure, lookback_days, skip_days, lambda_carry, construction, weights, rebalance, hysteresis, dead_zone)`
enters `spec_hash`. With `measure = px_to_high_28d` (M3 only) `lookback_days` and `skip_days` are null; in `score_raw` and in the embargo `L = 28` and `s = 0`.

### 8.2 Pipeline per decision `t_k` (pure, in the worker)

1. `U(t_k)` from 3.1 through the universe readers (as-of, causal).
2. Panel of inputs from `panel_pipeline` (MF-3) on the signal grid; only rows with knowledge `≤ t_k`
   (`availability='exchange_close'` for bars and hourly funding).
3. Score, rank, quintile (5.5) inside `U(t_k)`.
4. Membership by hysteresis (8.3) for the tranche due at `t_k`.
5. Leg weights (8.5), tranche aggregation (8.4), BTC hedge if configured (Step 5 e).
6. Dead zone on netted portfolio weights (8.6) ⇒ target weights `W(t_k)`.
7. Fills from the next bar open after `t_k` (Step 5 R5 `f_k > t_k`), costs (8.7), funding and margin (8.8).

Outcome reads (fills, funding, spreads, settlement) never reach steps 1–6 (Step 5 d0 and its AST guard).

### 8.3 Hysteresis state machine (per tranche, per name)

States `FLAT`, `LONG`, `SHORT`, evaluated at each of the tranche's decisions with `q = quintile` and `p = pct_rank`:
1. **Exit first:** `LONG` with `p < keep_long (0.70)` → `FLAT`; `SHORT` with `p > keep_short (0.30)` → `FLAT`; a name
   leaving `U(t)` → `FLAT` (delisting settles per 8.9).
2. **Then entry:** `FLAT` with `q = 5` → `LONG`; `FLAT` with `q = 1` → `SHORT`. Entry is defined by the quintile, so
   at `p = 0.20` (possible for `n = 11, 21, 26, …`) a Q2 name never enters short.
3. Because exit is evaluated before entry in the same step, a name jumping from `p = 0.9` to `p = 0.1` goes
   `LONG → FLAT → SHORT` in one decision, as in the research code.
Reported per decision: entries, holds in the buffer band (held while outside the entry quintile), exits, direct
flips. On the research route these appear as "enter", "held in band", "exit", "flip" (MC-7). Trials without
hysteresis use membership = entry rule only.

### 8.4 Tranches

`tranches_7`: seven sub-books, each 1/7 of gross, each rebalanced once a week on its own weekday at `time_utc`; the
portfolio target is the mean of the seven tranche weight vectors. A tranche's first week is formed at its first
decision (warm-up: the first 7 days hold `k/7` of gross while tranches form; reported, not hidden).
`weekly_saturday`: one book, decision Saturday `01:00` UTC on bars closed at or before 00:00 (5.1); the fill is the 01:00 1h bar,
or the 04:00 4h bar where no 1h bars exist, flagged `fill-4h`.

### 8.5 Leg weights

Per leg with members `S`, `k = |S|`, vols `σ_i = max(vol_30d_i, σ_floor)`:
- `inv_vol_uncapped`: `w_i = (1/σ_i) / Σ_S (1/σ_j)`.
- `inv_vol_capped`: `w_cap_eff = max(w_cap, 1/k)` (RD-5; `cap-relaxed` when `1/k > w_cap`); start from uncapped;
  repeat at most `k` times: set every `w_i > w_cap_eff` to `w_cap_eff` and redistribute the excess over the uncapped
  members proportionally to their current weights; stop when none exceeds. Exact (no tolerance loop): the projection
  terminates in ≤ `k` passes because each pass caps at least one new member. Invariants: `Σ w = 1 ± 1e-12`,
  `0 ≤ w_i ≤ w_cap_eff + 1e-12`.
- Leg notional: long `0.5 · G · E`, short `0.5 · G · E` (`G = gross_exposure`); with `hedge = btc_beta` and no short
  leg, Step 5 e's `G_eff = G / (1 + |b|)` rule applies: M2's long leg is `G_eff · E` and the BTC hedge
  `|b| · G_eff · E`, so gross stays `G · E`.

### 8.6 Dead zone

On the netted per-name portfolio weight `x_i` (sum over tranches and legs, signed): trade only if `|W*_i − x_i| ≥ δ`,
or `W*_i = 0` (exit), or `x_i = 0` (entry). Otherwise hold `x_i`. Then re-normalise nothing (the small drift is the
point; reported as `dead-zone-drift`, max and mean `|Σ x − target gross|`).

### 8.7 Cost ladder (extends Step 5 d1)

- Fee `φ`: Hyperliquid taker 0.00045, maker 0.00015 (V2, Tier 0). Stage 1 (Binance USD-M): VIP 0 taker and maker
  rates as published on the stage-1 creation date `[SPIKE: MF-0 reads and records them]`.
- Spread `σ_d` per name: the Step 5 rule (latest closed day's impact spread) from `lake_hl_ctx_hourly` (median of the
  day's hourly values) where it exists; otherwise a **spread prior** by 30-day notional bucket, flagged
  `assumed-spread`: ≥ $500M/day 1 bps; $100–500M 3 bps; $25–100M 8 bps; $5–25M 20 bps; < $5M 50 bps half-spread
  `[SPIKE: calibrated on the first 30 days of contexts; the calibrated table is frozen before any trial runs]`.
  Stage 1 uses the same prior table on Binance notional.
- Weekend multiplier: fills whose reference bar opens on Saturday or Sunday UTC multiply `σ_d` by **2.0** (A20).
- Ladder axes: `{taker, maker_share 0.5}` × `m ∈ {1, 1.5, 2}` × `{weekend rule on, off}` = **12 replays per trial**;
  the headline cell is taker × 1 × on. `maker_share 0.5` assumes half the notional fills at the reference open at
  maker fee with zero spread and the rest as taker, a stated assumption (A24); no adverse-selection model.
- Impact beyond the impact notional (20 k USDC majors, 6 k others) counted as `exceeds-impact-notional` (Step 5).
- **Constants digest `[STEP-5 SYNC]`:** the fee table, the frozen spread prior, the weekend multiplier and the margin
  assumptions (8.8) are one JSON file, `api/analytics/backtest/xs_factor/constants.json`, whose sha256 joins Step 5's
  `run_digest` inputs (Step 5 hashes `margin_tiers.json` the same way).

### 8.8 Funding, margin, liquidation

- Step 5 d2–d4 per leg. Funding source for every name: the all-perp hourly series (4.2); fallback venues only for
  BTC/ETH.
- **Oracle proxy on the 4h grid `[STEP-5 SYNC]`:** where 1h bars exist, Step 5's proxy (open of the 1h bar at `h`);
  else the open of the 4h bar containing `h` for each of its four hours, flagged `oracle-proxy-4h` with an hour count.
- **Margin tiers per name `[STEP-5 SYNC]`:** Step 5's `margin_tiers.json` covers BTC/ETH. For other names: the
  `max_leverage` from `lake_hl_ctx_hourly` (or the earliest archived `meta` before it) with maintenance margin = half
  the initial margin at max leverage (the research's formula, V1 source); before any capture exists, an assumed
  `max_leverage = 3` (conservative), flagged `assumed-margin-tier`.
- Each name is its own isolated-margin position at `leverage_per_leg`; liquidation checked intrabar on hourly bars
  where they exist, else on 4h bars with `liquidation-check-4h` (a coarser check can miss a wick; the flag counts the
  position-days checked at 4h only).

### 8.9 Delisting and hedge

- A held name whose `delisted_by(t)` turns true is closed at the settlement price (4.4) at the first decision after
  its last bar, with fees at taker, no spread (settlement), and counted per trial.
- `btc_beta` hedge per Step 5 e, `β_i` from 5.7; any unavailable `β_i` drops that name from the long leg for the
  decision (not the whole basket as in Step 5's small baskets, because one missing beta out of 5–10 names should not
  flatten the factor) `[STEP-5 SYNC: Step 5 e amended for kind xs_factor only]`.

### 8.10 Outputs (per trial, worker-written, Step 6 ledger first)

- Daily log return vector (headline cell), ledger identity: `Δequity = PricePnL + FundingPnL − Fee − Slippage`
  integer-exact (Step 5 d4), split by leg and by tranche.
- Per decision (Parquet under the trial's result folder, outside the repo): `U(t)` size, dispersion block, members per
  state, weights, `w_cap_eff`, `beta_gap_btc`, turnover (two-way, % NAV), dead-zone suppressed trades, costs by
  ladder cell, funding by leg, margin utilisation max, liquidations, delistings.
- Aggregates: annualised turnover, gross vs net, funding drag per leg, long-leg vs short-leg return, short-leg jump
  count (days with a short member's 1-day return > +30 %), mean log return, ruin.

---

## 9. Validation and governance (MF-5): Step 6 addendum `[STEP-6 SYNC]`

### 9.1 Pre-registration and campaign records `[STEP-6 SYNC]`

Hypothesis text is written before the first trial (Step 6 requires it). No grid search on Hyperliquid. Changing any
registered value is a new trial and counts in `N_eff`. Step 6's `campaigns` table gains, **inside its own 2 → 3
migration** (MF-5 lands with the Step 6 PLAN, so the columns exist from the table's creation and no existing row's
`canonical(row)` changes): `stage ∈ {none, stage1, stage2}`, `freeze_date` (nullable), `registered_specs_json`
(sorted `spec_hash` list with each trial id and role), `candidate_spec_hash` (nullable), `carried_looks` (integer,
default 0). For `xs_factor` campaigns `instrument = 'xs:<venue>:<universe>'`. A trial whose `spec_hash` is not in
`registered_specs_json` gets 409 `unregistered-spec`.

**Selected trial `[STEP-6 SYNC]`:** when `candidate_spec_hash` is set, Step 6's DSR, PBO rank and confidence gate are
computed for **that** trial, not for the highest-Sharpe one; the report also prints which trial had the highest
Sharpe and its DSR, so a better-looking alternative is visible but cannot be promoted by the report.

### 9.2 Registered trials (campaign "Momentum, cross-section, core perps")

| Id | Purpose | Universe | Grid | L / s | λ | Construction / weights | Rebalance | Hyst. | Dead zone |
|---|---|---|---|---|---|---|---|---|---|
| M0-7 | 0xArchive parity (gross and net) | all eligible | 4h | 7 / 0 | 0 | Q5/Q1, inv-vol uncapped | weekly Saturday | none | 0 |
| M0-14 | 0xArchive parity | all eligible | 4h | 14 / 0 | 0 | same | weekly Saturday | none | 0 |
| **M1** | **Primary** | top25 | 4h | 14 / 1 | 0.25 | Q5/Q1, inv-vol capped 0.25 | tranches_7, 17:00 | 80/70–20/30 | 0.015 |
| M1-T50 | Universe robustness (A1) | top50 | 4h | 14 / 1 | 0.25 | capped 0.15 | tranches_7 | 80/70–20/30 | 0.015 |
| M2 | Long leg + BTC beta hedge (A6) | top25 | 4h | 14 / 1 | 0.25 | Q5 only, capped 0.25, `btc_beta` | tranches_7 | enter 0.80 / keep 0.70 | 0.015 |
| M3 | High-proximity variant (A3), `measure = px_to_high_28d` | top25 | 4h | — | 0.25 | score uses `px_to_high_28d` in place of `ret_{14,1}` (same z, same tilt) | tranches_7 | 80/70–20/30 | 0.015 |

Stage 2 registers the six specs above (minus any element stage 1 rejected, 9.3); `N_raw = 6` at most, M1 is the
candidate (`candidate_spec_hash`), the others are reported beside it. DSR deflates by `N_eff` from all of them plus
the carried looks from stage 1 (9.3), so reporting them is not free, and that is intended. M4 is not registered (Q8 = B,
14-12-26).

### 9.3 Two-stage protocol (A29), N accounting and robustness

- **Stage 1 campaign, Binance USD-M, 1d grid, 2020-01-01 → 2024-08-31 (243 weeks).** Registered set: the six specs
  of 9.2 on `binance-usdm` (decisions per 5.1) **plus six element-off twins of M1**, one per structural element
  (skip → 0, λ → 0, hysteresis → none, tranches → weekly Saturday, dead zone → 0, caps → uncapped): `N_raw = 12`.
  Stage 1 may **reject** an element of M1 only by the pre-registered rule "drop the element if M1's net Sharpe minus
  its twin's is < 0 with the Step 6 stationary-bootstrap 95 % upper bound < 0"; it can never add a variant.
  Redenominations (`1000PEPEUSDT`-style symbols, symbol changes, relistings) are separate instruments; a 1-day return
  above +300 % or below −90 % next to a symbol event is excluded as `redenomination-suspect` and counted.
- **Stage 2 campaign, Hyperliquid, 4h grid, ≈ 2024-09 → freeze date (≈ 119 weeks):** the surviving registered specs,
  each run once. `carried_looks = 6` (each stage-1 element decision is a look) and is added to stage 2's `N_eff` as if
  six unknown trials, so stage-2 DSR deflates for the stage-1 selection. The freeze date is recorded at creation;
  data after it is a one-look holdout for a later confirmation.
- **Robustness runs**, only through a campaign-owned generator, `POST /api/backtest/campaigns/{id}/robustness`, never
  through the ordinary job endpoint:

  | Generator | For | Count | Fields (in the row's `spec_hash`) |
  |---|---|---|---|
  | `offsets7` | weekly specs (M0) | 7 (offset 0 is the trial itself, so 6 new) | `offset_days ∈ 1..6` |
  | `subuniverse50` | the candidate only | 50 | `seed = int(candidate digest[:8], 16) + i`, `fraction = 0.8` |
  | `loo1` | the candidate only | 1 | `excluded_name` = largest absolute PnL contributor of the candidate's headline run |

  Each run uses the headline cost cell only (1 replay, not 12). Rows carry `role = 'robustness'`,
  `parent_trial_id` = a registered trial of the same campaign, and the generator fields; at most 57 per candidate and 6
  per weekly spec. Any `robustness` row not created by the generator, or beyond the caps, is rejected by
  `trial_ledger.append_trial` (AC-MF-26). Robustness rows are hash-chained, carry return vectors, are excluded from
  ONC, PBO and DSR selection (the fixed selection rule cannot pick them), and their count heads every report. This is
  the one exception to "every data-reading run adds to `N_eff`" `[STEP-6 SYNC]` Q5.
- **Cost hypotheses** from MC-11 are measured, not assumed: H-COST-1 (hysteresis turnover reduction, from the stage-1
  twin), H-COST-2 (tranches + dead zone vs weekly), H-COST-3 (timing-luck band of M0 vs M1). Reported with bootstrap
  intervals.

**N accounting summary:** stage 1 `N_raw = 12`; stage 2 `N_raw ≤ 6` plus `carried_looks = 6`;
robustness rows add 0 under Q5 = A; H-CARRY and H-REV are separate campaigns with their own `N`.

### 9.4 Reports and CPCV for `xs_factor` `[STEP-6 SYNC]`

Step 6's report plus, for `xs_factor` campaigns:
- **Purging and embargo.** `xs_factor` has no `signal_lane`, so Step 6's lane-based embargo does not apply. Each
  decision `t_k` has `prediction_time = t_k` and `evaluation_time = t_k + 7 days` (one tranche holding); the embargo is
  `E_xs = max(⌈0.01·T⌉, L + s + 7)` days (22 days for M1: 14 + 1 + 7; 21 for M0-14; 35 for M3), and CPCV purges any training decision whose
  `[t_k, t_k + 7 d]` overlaps a test fold. AC-MF-36 tests it.
- **MinTRL** at `SR* = 0`, 95 %, from the candidate's own skew and kurtosis, on daily returns **and** on
  non-overlapping weekly sums (overlapping tranches make daily returns autocorrelated, which PSR's iid assumption
  ignores); the larger is shown. Line: "Observations: T = … weeks | MinTRL at the observed Sharpe: … weeks".
- **Mean log return** (annualised) and ruin next to the Sharpe (A5).
- **Leg attribution** (long, short, hedge) and the short-leg jump count (A6).
- **Fourth regime axis, market state** (A11): BTC trailing 90-day log return sign × trailing 30-day sign, as known at
  `t_k` (up/up, up/down, down/up "rebound", down/down), marginals only, `n < 30` ⇒ `insufficient`.
- **Dispersion conditioning:** returns bucketed by the decision's dispersion IQR tercile (descriptive, not a filter;
  a filter would be a new trial).
- `confidence_gate` exactly as Step 6 (on the named candidate, 9.1); MinTRL does not change the gate, it states the
  sample's power.

### 9.5 Separate campaigns (own `N`)

H-CARRY (standalone cross-sectional funding carry: long lowest `funding_5d`, short highest, capped inverse vol,
tranches; A15) and H-REV (short-horizon reversal in the 51–100 notional tail, 7d, cost-gated, A2). Each is
pre-registered with at most 2 trials. They are listed here so the alpha is not lost; they run after the M campaign's
stage 2, in order H-CARRY then H-REV.

### 9.6 Power, stated up front

Required annualised Sharpe for DSR ≥ 0.95 (weekly-equivalent, skew −0.8, excess kurtosis 6, the research's
`σ_SR = 0.50` illustration). Step 6 computes the real hurdle from daily returns with `V = max(V_clusters, 1/(T−1))` and, since 24-12-26, the larger of that hurdle and the best Sharpe the same trials reach by luck,
which is usually higher than this table:

| T (weeks) | N = 1 | N = 3 | N = 5 | N = 10 |
|---|---|---|---|---|
| 81 (0xArchive span) | 1.48 | 1.98 | 2.18 | 2.41 |
| 119 (HL 4h span, ≈ 2024-09 → 2026-12; stage 2) | 1.19 | 1.67 | 1.86 | 2.08 |
| 243 (Binance stage 1, 2020-01 → 2024-08) | 0.80 | 1.26 | 1.45 | 1.65 |

MinTRL at observed SR 1.0 / 1.5 / 2.0: 162.7 / 79.3 / 49.4 weeks. Read plainly: stage 2 (`N_raw` 6 + 6 carried looks)
can only clear if the net Sharpe is above roughly 2.1; a cleared stage 1 with an uncleared stage 2 is the expected
outcome and is shown as "below MinTRL", not as failure. The research route never hides this (10.4).

---

## 10. Research route `/research/momentum` (MF-6)

### 10.1 Placement and governance

A sub-route of `/research` (D-40 research workspace), approved in D-44 (section 13): it may show quintiles, states,
weights and backtest statistics, each headed "Hypothetical research result" with ingest cutoff, code commit and spec
hash (D-40). Vocabulary: long / short, maker / taker, positive / negative, enter / held in band / exit; no
`LABEL_PATTERN` word in source. It reads only Step 6/MF-5 results and the latest **as-of factor snapshot** written by
a worker job of a new kind, `xs_factor_snapshot`: daily after the 17:00 decision, same code path as a replay's last
decision, and a **non-trial job** (no return vector, no statistics, no ledger row, never counted in `N_eff`; it stores
only the as-of book of each registered spec) `[STEP-6 SYNC]`.
Mounts `<FreshnessStrip />`; every chart mounts `<ChartStatus />`; one `AppNav` entry under Research; added to
`route-inventory.ts`.

API (`api/routers/research_momentum.py`, registered in `PAGE_ROUTER_CONTRACTS` with domain `research_lake`, the
Step 8 domain `[STEP-8 SYNC]`; if Step 8 has not merged, MF-6 registers the domain itself):

| Method and path | Content |
|---|---|
| `GET /api/research/momentum/snapshot?universe=top25&lookback=14d&skip=1d&carry=0.25` | Latest factor snapshot for a **registered** spec only (closed grid; 404 for others): per name `ret`, `vol_30d`, `funding_5d_apr`, `score`, `pct_rank`, `quintile`, state, `w`, `beta_btc`; dispersion block; `beta_gap_btc`; as-of |
| `GET /api/research/momentum/campaigns` | Campaign list with stage, trials, report ids |
| `GET /api/research/momentum/campaigns/{id}/report` | Step 6 report + 9.4 additions, robustness bands, cost hypotheses |
| `GET /api/research/momentum/watchlists` | Concentration view (10.6) |

No endpoint takes DSR, PBO or a Sharpe as a sort or filter (Step 6 rule).

### 10.2 Shell and URL state

All view state in the URL (`mf_u` universe, `mf_l` lookback, `mf_s` skip, `mf_c` carry, `mf_r` rebalance mode,
`mf_cmp` comparison), parsed by a pure module like `view-params.ts`; bad values dropped and named. A "parity" chip
appears when the view equals M0 (λ 0, skip 0, weekly). Only registered specs can be selected, so the page cannot be
used as a manual grid search (and every report it shows is a logged trial).

### 10.3 Panels (the research's four surfaces, re-homed)

1. **Dispersion and regime strip:** cross-section IQR and SD of `score_raw` with its 180-day position as
   `share_below` text; mean `funding_5d_apr` of Q5 vs Q1; `beta_gap_btc`; the governance strip (10.4). Numbers with
   units, no colour by value.
2. **Cross-section table:** native `<table>` (PT QU-2), sortable, `aria-sort`, quintile shown as text "Q5" … "Q1" and
   by a ▲ (Q5) / ▼ (Q1) glyph, long rows with the long ink and continuous edge, short rows with the short ink and
   dashed edge (section tokens), state text, `w` with a "cap" mark at `w_cap_eff`.
3. **Attribution drawer:** waterfall gross price → funding → fees → slippage = net, per leg, single y axis; gross
   never shown without net beside it (A7); the 7-offset timing-luck band for weekly specs.
4. **Churn and tranche panel:** two-way turnover per decision, share suppressed by hysteresis and by the dead zone,
   the 7-tranche calendar.
5. **Campaign report:** Step 6 `ValidationReport` components reused (`EquityPathsChart`, `IcChart`,
   `ForwardReturnChart`, `LowNWarning` pattern) plus leg attribution and the market-state table.

### 10.4 Governance strip (fixed, non-dismissable)

"Campaign: Momentum, cross-section, core perps · candidate M1 · net Sharpe 1.14 (gross 1.58) · observations: T =
119 weeks · MinTRL at the observed Sharpe: 163 weeks · trials counted: 12 (6 here + 6 carried from stage 1), N_eff 9 ·
DSR: 0.41 · below MinTRL" (numbers illustrative; never seeded into fixtures as if measured). Values are the latest report's. Shown on every panel of the route, never collapsible.

### 10.5 Design and accessibility

Section tokens and the OKLab neutral ramp from PT-UI 5.1–5.2 (no new tokens; the research's Okabe-Ito hexes fail
contrast, V14); quintile and state always carry text and glyph, never colour alone (SC 1.4.1); WCAG 2.2 AA with the
axe tag set PT TT-7 introduces; keyboard: table `role="grid"` navigation as PT 8.7; Dusk via `data-board-surface`.

### 10.6 Watchlist and universe concentration (research route only)

For the 30-coin screener watchlist and for the Pair Trading universe: count of names per quintile of the selected
registered spec, mean `pct_rank`, mean `funding_5d_apr`, mean `beta_btc`, and names not in the factor universe with
the reason (not listed on HL, below Top-25, Hyperp, age). Text form: "6 of 24 watchlist coins are in Q5 of
top25 · 14d · skip 1d · λ 0.25 on 14-12-26 17:00 UTC." It is a description of where names sit, on a research route
(D-40); it never appears on `/screener` (MC-8).

---

## 11. Discovery hooks (MF-7): Steps 7–8 `[STEP-7 SYNC]` `[STEP-8 SYNC]`

- Step 7 `LEAF_CALENDARS`: the existing prefixes already cover `ohlcv:*:*:1d:*` (`daily_native`) and
  `ohlcv/perp:*:*:{15m,1h,4h}:*` (`exchange_24x7`). MF-7 adds only `funding:*:*:1h:*` and `funding:*:*:8h:*` to
  `exchange_24x7` sub-daily (expected 24 and 3 per day; `how ∈ {sum, mean, last}` with the existing coverage rules,
  so a daily funding sum needs all 24 hours). No cross-sectional DSL operator is added (the DSL is per-series by
  design; adding `xs_rank` would change Step 7's complexity accounting and is left to a Step 7 revision).
- Step 8: a discovery campaign may name the momentum campaign's universe as its basket source; its trials count in that
  campaign's `N_eff` (same family), never in a fresh campaign. CTREND-style composites (A4) are an allowed domain,
  under Step 7's 7-node cap.
- Gates: AC-MF-37 (calendar entries resolve and a partial-day funding sum is null), AC-MF-38 (a discovery trial on
  the momentum universe lands in the momentum campaign's `N_eff`).

---

## 12. Execution boundary (Steps 9–11)

Out of scope. D-42 limits execution to BTC and ETH, long-only (`allow_short = false`, D-33), isolated subaccount,
Phase 3 tranche ≤ $2,000. A live momentum factor would need a **new owner decision** covering at least: the
instrument list (Top-25 names change weekly), shorts, per-name kill switches, the delisting path, minimum order size
($10) against 1/7-tranche × 5-name legs at $2,000 equity (≈ $28 per order at 0.5 gross: below practical size), TCA
for maker-share and TWAP (A24), and HIP-3 exclusion. Nothing in MF-1..MF-7 creates a path from a factor result to an
order; Step 9's `mu_source = step6_report` cannot reference an `xs_factor` report (asserted by a test in MF-5).

---

## 13. Governance: D-44 (approved 14-12-26) and touched rules

### D-44 Momentum data on monitoring pages and a momentum research route
- **Decision:** (owner, 14-12-26) (1) Monitoring pages may show **measured trailing returns** (fixed windows, with
  and without a one-day skip), return per unit of trailing volatility, distance to the recent high, funding paid over
  the same window and the return net of funding, for the Pair Trading universe and the equities list, computed in
  Python from completed bars, each with window, coverage and cross-section distribution. They never show a quintile,
  rank number, score, basket or universe membership, hysteresis state, weight or any label derived from these
  values; a column may be sorted by the user, never ordered by default. The owner accepts that sorting by return per
  unit of volatility orders coins as the research's raw score does: it is shown as data, never as a rank. (2)
  `/research/momentum` is a research route under D-40: it may show cross-sectional scores, percentile ranks,
  quintiles, states, weights and hypothetical backtest statistics for registered factor specs only, with the D-40
  header. (3) No factor output feeds the D-33 hand-over, the D-34 direction engine or any execution rule set.
- **Date:** 14-12-26. **Reason:** the owner wants momentum data across the universe and a factor workbench; D-2 bans
  momentum tags, D-40 already confines scores to research routes.
- **Alternatives:** factor terminal on `/screener` (rejected: D-2); no monitoring data (rejected: the owner's ask);
  no vol-scaled column on monitoring pages (rejected by the owner 14-12-26, Q9 = A).
- **Consequences:** a whole-word `MOMENTUM_WORDS` payload gate joins `api/tests/pair_trading/no_verdict.py`; D-40's
  research route list gains `/research/momentum` with **no** `LABEL_PATTERN` allowance; the Pair Trading constraint
  "zero new external collectors" is lifted once, for the funding and perp-close columns' lake read (Q4); PT-UI's
  keymap (8.7) gains key `5` for the new column group. Spec: `momentum-factor_14-12-26/momentum-factor_SPEC_14-12-26.md`.
- **Status:** approved by the owner (j) on 14-12-26; to be recorded in `decisions.md` with the MF-2a PR.

| Rule | Effect | Must not be weakened |
|---|---|---|
| D-2 | Clarified for one data family: past-return numbers are data; ranks, quintiles, states are verdicts | Every D-2 deletion stays; no momentum tag anywhere outside research routes |
| D-3 | Untouched | 30-coin screener cap |
| D-40 | `/research/momentum` added | D-40 header, no monitoring import of research modules |
| D-42 | Untouched | Execution scope |
| PT "zero new collectors" | Lifted once for funding columns (Q4) | Bars-derived columns read only `bar_store` |

---

## 14. Sequencing: where each slice lands

| Order | Slice | Lands with | Needs | Can start |
|---|---|---|---|---|
| 0 | **MF-0** Step-zero spikes: candle depth per interval, delisted names in `candleSnapshot`, Hyperp identification, settlement price, HL base-volume units, Binance delisted symbols, fetch timing at 300 weight/min, RSS of the 6.6 computation on a copy of real bars | — (report only, like Slice 1a step zero) | none | **now**, on a cloud machine, not the 8 GB PC |
| 1 | **MF-2a** Trailing returns, bar-derived columns (Screen group 5, drawer block, `/equities` panel) | **PT-UI-2** (uses its Screen groups and `distribution` block) for Pair Trading; `/equities` independent | PT-UI-1, TT 2 → PT-UI-2; **D-44 approved** (the keymap key `5` and the collector lift are PT-UI amendments, D-44 consequences) | after PT-UI-2 merges; the `/equities` panel can go first |
| 2 | **MF-1a** Day-one candle backfill to the archive (1d, 4h, 1h), then archive-only forward capture (bars, all-perp funding, hourly contexts) | Supervisor datasets, no lake | Q6 (an early, archive-only application of D-39) | **done**: PR #338, live since 21-12-26 |
| 3 | **MF-1b** Lake datasets + backfill | **Step 1 addendum A3** | Step 1 EXECUTE, D-39 | with Step 1 |
| 4 | **MF-2b** Funding columns | — | MF-1b live, Q4 | after MF-1b |
| 5 | **MF-3** `xs_feature` ops | **Step 2 addendum** | Step 2 | with Step 2 PLAN |
| 6 | **MF-4** `xs_factor` engine | **Step 5 addendum** | Step 5, MF-1b, MF-3 | with Step 5 PLAN |
| 7 | **MF-5** Campaign, robustness role, reports | **Step 6 addendum** | Step 6, MF-4 | with Step 6 PLAN |
| 8 | **MF-6** `/research/momentum` | after Step 6's `/backtest` (reuses its components) | MF-5, D-40, D-44 | after Step 6 |
| 9 | **MF-7** Leaf calendars, discovery basket | Steps 7, 8 | Steps 7, 8 | with those steps |
| — | Execution | none | a new decision (12) | — |

Pair Trading's frozen order (TT 1a → 7) never waits for an MF slice; MF-2a is one more column group in PT-UI-2's
Screen or a follow-up PR right after it (Q1 decides the title, not the timing). Every MF slice follows
RIPER-5 (PLAN, PVL, EXECUTE tests-first, EVL, owner preview on the data copy, merge, timed live check).

---

## 15. Compute and memory budgets (the 8 GB PC)

The owner's PC (8 GB RAM) froze twice under load on 13–14-12-26. Until the laptop server (ops spec) exists:

| Work | Where | Budget |
|---|---|---|
| MF-2 columns | `mysite-api` inline | ≤ 60 MB RSS increase, p95 ≤ 250 ms warm (6.6) |
| MF-1a/b fetches | supervisor jobs | ≤ 150 MB RSS per job; one MF fetch job at a time (supervisor lane); streaming JSON → archive, never the whole backfill in memory |
| Backfill | supervisor, nightly window | resumable cursor; the job yields after 20 minutes and resumes next tick; never runs while a research job runs |
| MF-4/5 replays | `mysite-research-worker` | Polars lazy + per-trial panel ≈ 230 names × 5,000 4h bars × 12 float64 ≈ 110 MB; worker cap 1.5 GB on the PC (Step 1 DuckDB `memory_limit` 2 GB stays the ceiling); robustness runs strictly sequential; `threads ≤ 2` on the PC |
| MF-0 spikes | cloud/agent machine | never on the PC |

Any MF job checks free memory at start (`/proc/meminfo` on Linux, `GlobalMemoryStatusEx` via `ctypes` on Windows; no
new dependency) and defers with `low-memory-deferred` below 512 MB available for archive fetches (as built, PR #340) and below 1.5 GB
for replays.

---

## 16. Files

**New:** `api/analytics/momentum/{__init__,trailing}.py`; `api/models/momentum.py`;
`api/data/{hl_perp_bars_adapter,hl_funding_all_adapter,hl_ctx_hourly_adapter,binance_usdm_xv_adapter}.py`;
`api/analytics/transforms/causal/xs/*.py` and the plain ops in `causal/`;
`api/analytics/backtest/xs_factor/{spec,universe,construct,hysteresis,weights,costs,report}.py`;
`api/routers/research_momentum.py`, `api/models/research_momentum.py`; `web/app/research/momentum/page.tsx`,
`web/components/research/momentum/*`, `web/lib/api/research-momentum.ts`, `web/lib/types/research-momentum.ts`,
`web/lib/research/momentum-params.ts`; `web/components/pair-trading/screen/ReturnsGroup.tsx`,
`web/components/equities/TrailingReturnsPanel.tsx`; tests listed per acceptance criterion.

**Changed:** `api/data/dataset_registry.py` (four datasets, MF-1); `api/routers/pair_trading/screen.py` and its
models (group `returns`); `api/routers/equities.py`; `api/tests/pair_trading/no_verdict.py` (models, requests,
`MOMENTUM_WORDS`); Step 1–2–5–6 modules per their addenda; `web/components/shell/AppNav.tsx`,
`web/e2e/route-inventory.ts` (MF-6 only); the D-40 monitoring-import guard's module set.

**Untouched:** `api/data/perp/**`, `pair_trading/bar_store.py`, `selection.ts`, the frozen timetable, `globals.css`,
`BANNED_COPY_RE`, `LABEL_PATTERN`, `api/execution/**`, `direction_store.py`, `watchlist.py`, `equities_store.py`.

---

## 17. Non-goals

Live or paper trading of the factor; any order, rule set or allocator input from a factor result; a factor terminal
on any monitoring page; buying 0xArchive or any paid feed; hourly-history reconstruction beyond what the free API
serves; parameter grids on Hyperliquid data; vol-targeting overlay; CTREND replication; adaptive re-optimisation,
trailing stops or asymmetric 70/30 legs; Okabe-Ito or Cividis palettes; a returns table on `/screener`; HIP-3 equity
factor trials before MinTRL is reachable; forecasts or "expected" values of any kind. Kept as later options, not in
scope: online FDR control across campaigns (oFDR) and a Hyperliquid 1d transfer extension back to 2023 (a new
campaign with its own `N`).

---

## 18. Acceptance criteria (Hard Exit Gate per slice)

**MF-0**
- AC-MF-1. A step-zero report answers every `[SPIKE]` in this spec with evidence (request, response excerpt, date) or
  records the fallback taken; no code on `main`.

**MF-1 (a, b)**
- AC-MF-2. Each adapter respects the shared 300 weight/min bucket: a test with a fake clock proves ≤ 300 weight in any
  60 s window and halving after a 429.
- AC-MF-3. Archives are write-once (`not path.exists()` + `cache._atomic_write_bytes` + sha256 sidecar); a re-run writes
  nothing new.
- AC-MF-4. Funding `1h` series: `event_ts` = period open, `exchange_close` knowledge = payment hour + 60 s (4.2, 5.1); pre-2023-06-08
  spreading reproduces the event sum exactly; `|r| > 0.005` raises; BTC/ETH agree with the b5 mirror hour by hour.
- AC-MF-5. Delisted names are ingested (bars and funding) until their last bar; a name absent from today's universe
  keeps its history; the causal canary passes with `max diff = 0.0` on every new series.
- AC-MF-6. Backfill resumes from its cursor after a kill at any point with no duplicate and no gap (W2).
- AC-MF-7. Lake size after backfill and 30 days forward ≤ the 4.5 estimate × 1.5, else the estimate is revised before
  MF-4 PLAN.
- AC-MF-35. `excluded-not-yet-known` (4.6) is counted per report; a share above 2 % of eligible name-decisions
  fails the run and moves the decision time or the fetch order before any trial is accepted.

**MF-2**
- AC-MF-8. Every field in 6.2 matches a hand-computed fixture to 1e-12, including gap and short-history codes.
- AC-MF-9. Payload field names and enum values pass `FIELD_WORDS`, `VALUE_WORDS`, `COMOVE_WORDS` and `MOMENTUM_WORDS`;
  no rank, quintile, score or state field exists in any monitoring model (schema test).
- AC-MF-10. Default row order equals the universe order; no rank number is rendered (DOM test).
- AC-MF-11. `FreshnessStrip`, `ChartStatus` and `CoinGeckoAttribution` stay mounted in both Quant Mode states.
- AC-MF-12. Budget 6.6 measured on a copy of real bars (p95, cold, RSS) and recorded.
- AC-MF-13. `/equities` panel prints the same last close as the equities board for every ticker.
- AC-MF-14. Before MF-1b, funding cells show `funding-not-collected-yet`, never 0 or blank.

**MF-3**
- AC-MF-15. Every `xs_feature` op passes the panel canary (perturb any future row of any instrument ⇒ bit-identical
  past outputs) and the S2-G10 import guards.
- AC-MF-16. Ranks inside a mask equal `scipy.stats.rankdata(average)` within the mask; winsorised z equals a NumPy
  reference.

**MF-4**
- AC-MF-17. Reference path vs fast path bit-parity on a 60-day fixture (Step 5 rule).
- AC-MF-18. Weight invariants: `Σ w = 1 ± 1e-12` per leg, `0 ≤ w ≤ w_cap_eff`, `cap-relaxed` when `1/k > w_cap`; property
  test over random vols and `k ∈ [1, 50]`.
- AC-MF-19. Hysteresis: a `LONG → SHORT` flip is an exit then an entry in the same step (8.3), entry only by quintile; states reproduce a hand-made 10-name, 20-decision fixture.
- AC-MF-20. Tranche aggregation: with identical tranche books, `tranches_7` equals the single book; warm-up holds
  `k/7` of gross.
- AC-MF-21. Dead zone acts on netted weights; exits and entries always trade.
- AC-MF-22. Ledger identity integer-exact per leg and tranche; liquidation and delisting cases covered by fixtures.
- AC-MF-23. Outcome frames never reach the construction modules (AST guard as Step 5 G1).
- AC-MF-24. M0-7 and M0-14 reproduce 0xArchive's published method on a hand-checked 3-week fixture (gross), with the
  documented `fill-4h` difference.

**MF-5**
- AC-MF-25. The campaign refuses a trial whose spec is not in the registered set (409 `unregistered-spec`) and a second
  `candidate` with an existing `spec_hash`.
- AC-MF-26. Robustness rows: chained, carry returns, excluded from ONC/PBO/DSR selection, counted and listed in the
  report; a test proves a robustness row can never be the selected trial.
- AC-MF-27. MinTRL, mean log return, leg attribution, jump count and market-state marginals match reference
  computations.
- AC-MF-28. Stage-1 element rejection follows the pre-registered rule only; stage 2 runs each surviving spec once.
- AC-MF-29. Step 9 rejects any rule set whose `mu_source` references an `xs_factor` report.
- AC-MF-36. CPCV for `xs_factor` purges every training decision whose `[t_k, t_k + 7 d]` overlaps a test fold and
  embargoes `E_xs = max(⌈0.01·T⌉, L + s + 7)` days (9.4); a fixture with a planted leak fails.

**MF-6**
- AC-MF-30. Only registered specs are selectable; URL round trip reproduces the view; a bad key is dropped and named.
- AC-MF-31. Governance strip present and non-dismissable on every panel; gross never rendered without net.
- AC-MF-32. No `LABEL_PATTERN` word in source; quintile and state always with text and glyph; axe (WCAG 2.2 AA) clean on
  Paper and Dusk.
- AC-MF-33. No monitoring module imports `research_momentum` or `backtest/xs_factor` (D-40 guard).
- AC-MF-34. Concentration view counts match the snapshot exactly.

**MF-7**
- AC-MF-37. Calendar entries for `funding:*:*:{1h,8h}:*` resolve through Step 7's leaf calendar; a daily `sum` over
  a partial day is null, never a partial sum.
- AC-MF-38. A discovery trial on the momentum universe is appended to the momentum campaign and counted in its
  `N_eff`, never in a fresh campaign.

---

## 19. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| R1 The free API changes depth or weights | Backfill shorter than planned | MF-0 measures; archives make the lake rebuildable; spec states depth as measured |
| R2 Hyperp identification not possible from data | Contaminated universe | Owner-curated dated list (3.1 U5) |
| R3 Settlement price unavailable | Short-leg PnL bias on delistings | `settlement-proxy` flag and the bounding ladder cell (4.4) |
| R4 Binance survivorship incomplete | Stage 1 biased upward | `survivorship-incomplete` badge; stage 1 can only reject, never add |
| R5 The factor does not clear (most likely, 9.6) | Disappointment | The deliverable is honest measurement; the monitoring data is useful regardless |
| R6 Rate limit contention with other collectors | 429s, gaps | 25 % bucket, 4-hourly forward batches, halving on 429 |
| R7 PC memory pressure | Freezes | Section 15 budgets, deferral below 512 MB free (fetches) or 1.5 GB (replays), heavy runs after the laptop move |
| R8 D-2 drift through copy | Verdict words on monitoring pages | `MOMENTUM_WORDS` at payload level, copy test at DOM level |
| R9 Robustness-role exception abused | Hidden multiple testing | Robustness rows can't be selected, are always shown, and their count is in the report header |

---

## 20. Owner decisions (settled 14-12-26)

**Decided by the owner on 14-12-26, all as recommended: Q2 A, Q3 A, Q4 A, Q5 A, Q6 A, Q7 A, Q8 B, Q9 A.** Every
Q2–Q9 marker in this spec now reads as that answer. D-44 (section 13) was approved by the
owner on the same day.

| # | Question | Options | Recommended |
|---|---|---|---|
| Q1 | (Settled in r1.2) The monitoring title is "Trailing returns". "Momentum" as a monitoring title would contradict D-2's text, so it is no longer offered | — | — |
| Q2 | Where the factor terminal lives | A `/research/momentum` (D-40 + D-44); B a tab inside `/backtest` | **A**: the factor has its own snapshot and concentration views that are not backtests |
| Q3 | Signal grid and decision time | A 4h grid, decisions 17:00 UTC on the 16:00 bar (≈ 119 weeks of HL history); B 1h grid (208 days + forward only) | **A**; B can be registered later as a new campaign once 1h history has accumulated |
| Q4 | Funding and net-of-funding columns on the Pair Trading Screen | A allow (lifts "zero new collectors" for one lake read); B funding only on `/equities` and the research route | **A**: funding is half of the research's alpha and the collector belongs to the lake, not the section |
| Q5 | The registered trial sets (9.2, 9.3) and robustness runs outside `N_eff` through the capped generator | A approve both; B approve the sets, count robustness runs as trials | **A**, with the generator caps and R9 safeguards |
| Q6 | Start MF-1a (day-one candle backfill to the archive, then archive-only forward capture) before the lake, at 300 weight/min, as an early application of D-39 | A yes; B wait for Step 1 | **A**: 1h bars and hourly contexts older than 208 days, and 4h bars older than 833 days, are lost otherwise |
| Q7 | Binance USD-M as stage-1 validation venue (new free adapter or bulk files) | A yes; B Hyperliquid only | **A**: the only way to get > 3 years of perp history with funding for free |
| Q8 | Register the handover brief's blended score (`0.5·z(ret/vol) + 0.5·z(px_to_high_28d) − 0.25·z(funding)`) | A as a seventh trial M4, M1 stays the candidate; B not at all | **B** unless you specifically want it: it is not in the research and raises the stage-2 hurdle from ≈ 2.13 to ≈ 2.2 |
| Q9 | Show `ret_per_vol_14d` on monitoring pages, knowing a user sort reproduces the raw-score order (6.5) | A show it, named in D-44; B drop it from monitoring (research route only) | **A**: it is a measured ratio; D-44 states the equivalence so the choice is informed |

## Review log

### r1 → r1.1 (14-12-26): owner-supplied handover brief `feedback1.md`

The brief restates this spec for an implementation agent. Adopted: the governance strip names the campaign, the
candidate and net next to gross Sharpe (10.4). Not adopted, with reasons (the spec wins where they differ):

| # | Brief says | Why not | Spec |
|---|---|---|---|
| F1 | "Approved for Implementation (Revision 2)" | Status is DRAFT; Q1–Q8 are open; RIPER-5 needs PLAN, VALIDATE and the owner's ENTER EXECUTE MODE per slice | Status unchanged |
| F2 | Tier 1 "strictly maximum 30 assets", "keep within D-3" | D-3 caps the 30-coin screener watchlist only; the Pair Trading universe is about 74 coins and the ask is all of them | 3.2: every universe coin; D-3 untouched |
| F3 | Flat lake tables (`ts_utc, symbol, close, funding_rate_1h, …`) | Step 1's lake is one row per observation `(series_id, event_ts_utc, knowledge_ts_utc, value, quality_flag, source_version)`; flat tables lose knowledge time and break the canary | 4.1–4.2 series ids |
| F4 | One score blending 14d return and 28d high 50/50 | Not in the research and not registered; making it "the" score silently replaces M1 and makes M3 redundant | M1 and M3 stay separate; the blend is Q8 |
| F5 | Score code: row `shift()` on hourly bars, z and ranks over the whole panel, fixed `vol_floor 0.002`, left-join funding with no coverage rule | Repeats RD-1, RD-4 (MC-12), RD-6 and the 100 % funding-coverage rule; hourly contradicts the 4h grid (Q3) | 5.0–5.5 |
| F6 | M0-7 / M0-14 on "Core 25" | 0xArchive parity uses every eligible core perp (V6) | 9.2: `all` |
| F7 | M1-T50, M2, M3 have role "Robustness" | In this spec `robustness` rows leave `N_eff`; these three are alternative candidates and must count | 9.2 trials; 9.3 robustness = offsets, sub-universe draws, leave-one-out only |
| F8 | M2 with 80/70–20/30 and "Capped + Hedged" | M2 has no short leg; hysteresis is enter 0.80 / keep 0.70 only | 9.2 |
| F9 | `N_eff` from "the empirical correlation matrix of the 6 runs" | Step 6 uses denoised correlation + ONC with the `1/(T−1)` floor, counting `n_unknown` and `n_excluded` | Step 6 unchanged |
| F10 | UI in "Step 7 / 8"; MF numbering MF-2 = xs ops, MF-3 = engine, MF-5 = UI | Steps 7–8 are the AI firewall and discovery; UI lands with PT-UI-2 (Tier 1) and after Step 6 (Tier 2); slice ids here are referenced by the acceptance criteria | Section 14 order and ids |
| F11 | "Start the archive immediately" | Needs the owner's Q6 | Q6 |
| F12 | Example strip and dispersion numbers (`+38.4 %` vs `−12.6 %`) presented as content | Fabricated values must never reach fixtures or pages as measurements | Marked illustrative (10.4) |
| F13 | Six checklist tests | Covers about a sixth of the gate | Section 18, AC-MF-1..AC-MF-34 (now AC-MF-38) |
| F14 | Simplex loop caps on `w >= w_cap_eff` | Works, but re-caps members already at the cap every pass and never stops early | 8.5: cap on `w > w_cap_eff + 1e-12`, stop when none exceeds |
| F15 | Quintile hexes called Okabe-Ito | They are the section tokens `--pt-ink-long` / `--pt-ink-short`; reference the tokens, never hexes | 10.3, 10.5 |

### r1.1 → r1.2 (14-12-26): independent validator pass (PASS WITH PATCHES: 0 CRITICAL, 8 HIGH, 13 MEDIUM, 5 LOW)

All findings patched; the step-spec addenda and D-44 in the governance draft were patched in the same pass.

| # | Sev | Finding | Patch |
|---|---|---|---|
| V-F1 | HIGH | Archive-seeded rows were `seeded_from_cache` (not signal-usable) and a 16:00 decision could not see the 12–16 bar | Archive rows written as `backfill` before `first_live_mirror` (4.3); decisions 17:00 UTC (Saturday 01:00 for parity, 01:00 on 1d); funding known at `h + 60 s` (4.2, 4.6, 5.1) |
| V-F2 | HIGH | `8h` interval not in Step 1 grammar; `funding_5d` undefined on Binance | A3-7 adds `8h`; Binance events spread to hours first (4.1, 5.4) |
| V-F3 | HIGH | Unnumbered migration, digest break, no registered-set storage, unknown snapshot job kind | Columns folded into Step 6's own 2 → 3 migration; `stage`, `freeze_date`, `registered_specs_json`, `candidate_spec_hash`, `carried_looks`; `xs_factor_snapshot` job kind defined (9.1, 10.1) |
| V-F4 | HIGH | Step 6 deflates the highest-Sharpe trial, not the named candidate | Selected trial = `candidate_spec_hash`; highest-Sharpe trial printed beside it (9.1) |
| V-F5 | HIGH | Robustness role abusable; offsets/draws not in `spec_hash`; twins unregistered | Campaign-owned generator with fixed kinds, caps (57 / 6), headline cell only, fields in `spec_hash`; twins registered in stage 1 (9.3) |
| V-F6 | HIGH | N accounting across stages unclear; non-integer `N_eff` | Stage 1 `N_raw = 12`, stage 2 ≤ 6 + 6 carried looks; illustration uses integers (9.3, 10.4) |
| V-F7 | HIGH | CPCV embargo keyed on `signal_lane` | `E_xs = max(⌈0.01·T⌉, L + s + 7)` days, evaluation window 7 days; AC-MF-36 (9.4) |
| V-F8 | HIGH | `ret_per_vol_14d` + sort = raw-score order; drawer "Top-25" line is membership; Q1-B against D-2 | Equivalence named in D-44 and Q9; drawer prints 30-day notional as a number; Q1 settled (6.3, 6.5, 13, 20) |
| V-F9 | MED | HL survivorship before go-live; 4h window slides | `survivorship-incomplete` badge for stage 2 if the spike fails; day-one candle backfill in MF-1a (3.1, 4.3, 4.4) |
| V-F10 | MED | Fill grid, oracle proxy, per-name margin tiers, constants digest, ladder size | 5.1 fills; 8.8 proxy and tiers; 8.7 `constants.json` in `run_digest`; 12 replays |
| V-F11 | MED | No LONG→SHORT edge; `p ≤ 0.20` admits Q2 shorts | Exit-then-entry in one step; entry by quintile (8.3, AC-MF-19) |
| V-F12 | MED | Score sentence wrong; endpoint-only gap rule | 5.4 fixed; 5.0 strict window rule |
| V-F13 | MED | Cadence mismatch; fetch timing; backfill arithmetic | 4.1 = 4.6 (every 4 h, ordered); 1h backfill weight 104; ≈ 700 k weight ≈ 50 h ≈ 7 nights |
| V-F14 | MED | Storage derivation | 4.5: rows, bytes/row assumption, one-off size; measured by AC-MF-7 |
| V-F15 | MED | Series id collisions with b2/b5 | Distinct source ids and an ownership rule (4.1); spread rows listed in `meta_json` (4.2) |
| V-F16 | MED | Step 7 addendum wrong about `sum`; redundant entries; no gate | Only `funding:*:*:{1h,8h}:*` added, `sum` at full coverage; AC-MF-37/38 (11) |
| V-F17 | MED | `daily_notional` off-grid; mask order; `log_return` versioning | `derive` class and the four-stage `panel_pipeline` (7) |
| V-F18 | MED | Binance costs and redenominations | Fee spike, same spread prior, redenomination rule, bulk-file option (4.3, 8.7, 9.3) |
| V-F19 | MED | `share_below` history unbudgeted; `ret_net` on spot | 6.6 budget; `ret_net` on the HL perp close (5.4, 6.2) |
| V-F20 | MED | MF-2a missing D-44; PT-UI amendments unlisted; MF-1a not allowed today | 14 needs; D-44 consequences list keymap and collector lift; Q6 reworded |
| V-F21 | MED | Power table row 312 wrong | Row 243 weeks: 0.80 / 1.26 / 1.45 / 1.65; Step 6 hurdle note (9.6) |
| V-F22 | LOW | Substring matching of short words; missing words | Whole-word `MOMENTUM_WORDS`, added underperform, guaranteed, crash, strength (6.5) |
| V-F23 | LOW | AC ids collided with slice ids | Acceptance criteria renamed `AC-MF-n` everywhere, addenda included |
| V-F24 | LOW | Step 6 revision; D-44 shape | Step 6 cited as r2.2; D-44 aligned with the governance file |
| V-F25 | LOW | M2 long-leg notional | 8.5 states it |
| V-F26 | LOW | oFDR, HL 1d since 2023, autocorrelation | MinTRL on weekly sums too (9.4); oFDR and an HL 1d transfer extension listed in 17 |

---

## Sources checked (13–14-12-26)

- Hyperliquid docs: Funding; Fees; Info endpoint (`candleSnapshot` 5,000-candle limit, 500-element time-range
  responses); Rate limits and user limits (1,200 weight/min/IP). hyperliquid.gitbook.io.
- 0xArchive, "Hyperliquid momentum factor" product page (methodology, plan and credit pricing).
- Repo `jamiroV-code/psychic-train` at `5d4b4b7`: files listed under "Source hierarchy".
- Project files: quant Steps 1, 2, 5–11, governance D-39..D-42 r3, ops laptop server r2.1, Pair Trading Timetable v2
  rev 2.1 and UI upgrade rev 2.3.
- Research upload "Vertaald exemplaar van Hyperliquid Momentum Factor Quant Upgrade.md" (Dutch-translated), its
  embedded formula images (funding, carry-adjusted score, PSR/MinTRL, SR₀, liquidation price) and charts, and its 82
  cited works; grades in 1.2 are this spec's, not the research's.

### r1.1 review of the second handover brief `feedback2.md` (14-12-26), no spec change

The brief now follows r1.1 on status, the 74-coin universe, the lake row contract, M1, the trial roles, `N_eff` and the
compute guard. Remaining differences, where this spec wins: (1) `quality_flag 'raw'` is not in Step 1's closed set
(`ok`, `missing`, `provider_flagged`, `seeded_from_cache`, `backfill`, `absent`); (2) bar `event_ts_utc` is the bar
**open**, known at close, not the bar close; (3) its `xs_*` code still ranks over every row at `ts_utc` with no `U(t)`
mask (RD-4) and uses the deprecated `pl.count()`; (4) funding spreading is `rate / Δ` with `Δ` derived from event
spacing before 2023-06-08, not a fixed `/8` "pre-2023"; (5) quintile badges must use the section tokens, not Paper
hexes, or Dusk breaks; ▲/▼ mark quintiles, states are the words "enter / held in band / exit"; (6) "start the archive
immediately" still waits for Q6; (7) its five phases ignore that MF-3/4/5 land with the Step 2/5/6 PLANs and MF-2a
after PT-UI-2 (section 14); (8) it lists 6 of the 34 exit gates; all of section 18 applies; (9) the MF bucket is 300
weight/min for MF adapters, existing collectors keep their own pacing; (10) the cost ladder also needs the spread
prior, the `m` multipliers and the maker-share axis (8.7), and liquidation falls back to 4h with a flag (8.8).

### r1.2 owner decisions (14-12-26)

The owner approved the recommended answers to Q2–Q9 (Q8 = B: no M4). Recorded in section 20, 9.2, 9.3 and D-44
(alternatives line), in the Step 1, 6 and 8 addenda and in the governance draft. No requirement changed. The owner
then approved D-44 (14-12-26), recorded in section 13 and the governance draft.

### r1.2 review of the third brief `feedback3.md` (14-12-26), no spec change

The brief recommends the same option as this spec for every open question (Q2–Q9). Where it differs from the spec,
the spec wins: (1) stage 1 on Binance runs **2020-01-01 → 2024-08-31** (243 weeks), not "2020–2026"; running it into
2024-09 onward would overlap the Hyperliquid stage-2 window and leak the stage-2 sample into the element decisions;
(2) the research route uses the section tokens (`--pt-ink-long` / `--pt-ink-short`), not Okabe-Ito, which is a
non-goal (17); (3) Q6 protects 1h bars, hourly contexts and 4h bars older than 833 days; funding history stays
re-fetchable (V4); (4) its four phases are not the sequence: MF-2a waits for PT-UI-2 and D-44, MF-2b for the lake
(MF-1b), and MF-3/4/5 land with the Step 2/5/6 PLANs (section 14); (5) AC-MF-17 belongs to MF-4, and AC-MF-35..38 are
missing from its list; all 38 apply; (6) the Step 9 addendum (`xs-factor-not-executable`) is part of the wiring;
(7) under Q5 = B the 50 sub-universe draws would mostly cluster with M1 in ONC, so `N_eff` would not exceed 50; the
reason to keep them out is that they are sensitivity checks the fixed selection rule can never pick (9.3), not an
arithmetic blow-up; (8) "PLAN" is per slice under RIPER-5, starting with MF-0 (step-zero spikes) and, if Q6 = A, MF-1a.

## Post-merge sync log (22-12-26, main 40987387)

Re-read after the Narrative and Pair Trading sections were merged. Where this log and an older sync log differ, this one
wins.

| Item | On main | Effect |
|---|---|---|
| MF-1a | Built and live since 21-12-26 | Section 14 row 2 done; memory gate 512 MB for fetches |
| MF-0 | Not run as a separate report | The parts MF-1a proved (depth, weights, delisted names in the live archive) are read from its logs; the rest is step zero of MF-1b |
| Universe | 69 coins, some without a Hyperliquid perp | 3.2 already shows `no-hl-perp` |
| Beta | `co_movement` definition unchanged | 5.7 closed |
| MF-2a | Needs no other step | Can be built any time after Step R R1 |

Every `[SPIKE]`, `[PLAN VERIFY]` and `[STEP-n SYNC]` marker left in this spec is a check that the PLAN of this step runs
itself (step zero), against pinned versions or the merged code of an earlier step. If one fails, the fallback in the text
applies; where the text names none, the PLAN takes the stricter option and records it. None is a question for the owner.

## Audit fixes (22-12-26, checked against main 6e68b9db)

The owner had an agent audit the full set. Where this section and older text differ, this section wins.

| Point | Fix |
|---|---|
| Nav | `/research/momentum` has the chord `g m` (Step 4). |
| Queue path | `experiments.sqlite3` and `job_blobs/` live in `state/research/` (Steps 1 and 2). |
| Step Q (approved 23-12-26): page | The page question of `/research/momentum`: "What did the factor do, and how sure can one be?" Its main surface is the factor chart. Its PLAN also writes the budget file of the page (Step Q section (b); rule in handover section 7). No change of scope. |
| Step V (approved 23-12-26) | `lake_xv_binance_usdm` stores two more fields of a file it already reads, and `lake_hl_perp_bars` also 15-minute bars for BTC, ETH and SOL (Step 1 A3-8). The rules of M2's long leg stand in functions that Step V's `api/analytics/backtest/trend/panel.py` imports, so that its trial T6 uses the same code. No change to a trial, a count or a decision of this spec. |
| Consistency check (23-12-26) | 8.4 and AC-MF-24 named another time and flag for the weekly parity rule than 5.1; 5.1 holds (decision Saturday 01:00 UTC, flag `fill-4h`). AC-MF-4 now has the 60 seconds of 4.2. D-44 is approved everywhere. The universe has 69 coins, 74 stays as the upper estimate in the budgets. |
| Deep check (24-12-26) | 8.1 has a field `measure`: without it trial M3 could not be written down and would have had M1's `spec_hash`. The embargo of M1 is 22 days, not 21; the formula was right. 6.4 names the route as main can build it, 6.6 has the memory limit of section 15. The trials themselves do not change. |
