# Screener reads Pair Trading's stored bars (5-minute candles)

- Item: B-m
- Status: BLOCKED
- Reason: owner idea 2026-12-05; the screener section is outside the Pair Trading program, and the bar store only exists on the PC once Pair Trading is live (backlog B-h).
- Problem: the screener's own candles stop at 15 minutes. Pair Trading stores 1-minute candles for its 74-coin universe (Binance and Bybit spot) and derives complete 5-minute candles at read time, so the screener could show 5-minute candles without any extra exchange request.
- Source path: `api/data/pair_trading/bar_store.py` (`read_bars`, `read_usd_bars`, derived 5m/4h), owner conversation 2026-12-05.
- Fix: plan a screener change that reads the shared bar store directly (no copy, so one stored set and no drift) for coins the store covers, and keeps the screener's own source for everything else. Constraints: 5-minute history is 31 days (1-minute retention), 15m 90 days; only coins with a verified Binance/Bybit spot market; the store exists only where the collector runs; USD conversion via Kraken must be shown, or the unconverted quote read instead.
- Owner: screener section, after Pair Trading go-live (B-h).
