# Recheck: Step O spec r2.1 + r2.2 (22-12-26)

Checked against main `40987387`, Step R r3.2 and the owner's answers of 22-12-26. One lean pass, no subagents. Fixes are in
`step-O-site-operator-spec-r2.3-amendments.md`.

**Gate: PASS for O-0 and O-1, CONDITIONAL for O-2 (and the phases after it).** All 14 findings are fixed in the spec. O-0 and O-1 have no open spike: Groq passed; Gemma 4
failed, so Qwen stays primary (A16). Still open before the O-2 PLAN: S4 terms review and S9. Building waits until Step R phase R1 is planned or underway (owner).

| # | Severity | Finding | Fix |
|---|---|---|---|
| W1 | High | The daily snapshot stores no price, so `daily_reference_only` had no data source. Confirmed in code and on the PC's live file. | A11 |
| W2 | High | The snapshot keeps 14 days, so 30-day volatility and the "full history" replay could not work. | A11 |
| W3 | High | The layer 3 word list ran over descriptions, where "staked", "fund" and "treasury" are normal words: many ordinary coins would be held back. | A12 |
| W4 | Medium | Category slugs against display names; the class rules live in `coin_class.py`; "SoFiUSD" is missed by the word boundary. | A12 |
| W5 | Medium | Baseline out of date: PRs 337, 341 and 342 are merged. | A7 |
| W6 | High | OKX was first for displayed prices, but the owner rejected OKX feeds twice because its API Agreement 9.4 forbids display. | A13 |
| W7 | Low | Kraken already has approved terms and a host budget. | A13 |
| W8 | Medium | Three decision types cannot reach their case count. | A14 |
| W9 | Medium | r2.2 left OpenRouter in the provider table, and SambaNova and Gemini in other sections. | A1 |
| W10 | Medium | The A6 text forbade borrowing and allowed it on outage days. | A6 |
| W11 | Low | The settings validator caps daily calls at 100; Groq has one disabled model row. | A2 |
| W12 | Low | Mode name `enforce`; `maxCost` is not sent today; the spike script used a wrong coin id and missed four S1 checks. | A10, A15 |
| W13 | High | OD-O7 needs ranks 121-150, but the site fetches only 120 coins. | A15 |
| W14 | Medium | The two-model class check in O-0 relied on the O-1 gateway and used up a coin's whole call limit. | A15 |

Checked and correct: the capacity sums (343 calls a day with Gemma, 295 without, each Groq model at or under 196K tokens), 76 coins in
`identity.json`, the member and exit rules, `identity_min_corr` 0.2, the provider-host guard, and the DEX rule (10 %).
