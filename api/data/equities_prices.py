"""Cache-only, interval-independent ticker source selection and reference refresh."""
from __future__ import annotations

from dataclasses import dataclass
from uuid import uuid4
import pandas as pd

from api.data import ccxt_adapter, equities_calendar, equities_dxy, equities_hyperliquid as native, lse_adapter
from api.data.equities_instruments import source_info
from api.data.freshness import as_utc
from api.models.screener import SourceInfo
from api.data.equities_store import TICKER_RE

SYNTHETIC_ROOT = "equities_ecb"
SYNTHETIC = {"DXY": equities_dxy.SOURCE}
SYNTHETIC_CAVEATS = ("reconstructed-from-ecb-reference-rates", "close-only", "differs-from-ice-close-by-time-of-day")
_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}


def reference_fixing_at(now):
    """Mirror allowance after the adapter's ~14:15 Central European fixing.

    Weekday timing is a refresh policy, NOT proof of a TARGET session.
    Missing expected observations remain unknown rather than NYSE-stale.
    """
    local = as_utc(now).tz_convert("Europe/Brussels")
    at = local.normalize() + pd.Timedelta(hours=15, minutes=15)
    if local < at or local.weekday() >= 5:
        at = (local.normalize() - pd.offsets.BDay(1)) + pd.Timedelta(hours=15, minutes=15)
    return at.tz_convert("UTC")


def next_reference_refresh(now):
    local = as_utc(now).tz_convert("Europe/Brussels")
    at = (local.normalize() + pd.offsets.BDay(1)) + pd.Timedelta(hours=15, minutes=15)
    return at.tz_convert("UTC")


@dataclass(frozen=True)
class TickerSnapshot:
    ticker: str
    source: str | None
    frames: dict
    fetched: dict
    info: object
    outcomes: dict
    now: object
    listing_error: str | None = None

    def read(self, timeframe):
        df = self.frames.get(timeframe)
        support = self.info.supported_timeframes
        unsupported = support is not None and timeframe not in support
        reason = self.listing_error if self.listing_error in {"invalid-ticker", "unknown-ticker"} and (df is None or df.empty) else "unsupported-timeframe" if unsupported else "fresh-cache" if df is not None and not df.empty else "no-data"
        if df is None or unsupported:
            df = pd.DataFrame(columns=lse_adapter.OHLCV_COLUMNS)
        return lse_adapter.EquityOhlcvResult(self.ticker, timeframe, df, "ok" if not df.empty else "bad_symbol" if reason in {"invalid-ticker", "unknown-ticker"} else "unavailable", reason, source=self.source, caveats=list(SYNTHETIC_CAVEATS) if self.source == "ecb" else ["perp-not-spot", "trades-24-7"] if self.source == "hyperliquid" else list(lse_adapter.CAVEATS)), self.fetched.get(timeframe)

    def facts(self, timeframe):
        df = self.frames.get(timeframe)
        if df is None or df.empty:
            error = self.outcomes.get(timeframe, {}).get("error")
            return dict(stale=False, is_partial=None, errors=([error] if error else []) + ["unsupported-timeframe" if self.info.supported_timeframes is not None and timeframe not in self.info.supported_timeframes else "no-data"], gaps=False)
        last = as_utc(df["timestamp"].iloc[-1])
        errors = []
        outcome = self.outcomes.get(timeframe, {})
        if outcome.get("error"):
            errors.append(outcome["error"])
        at = as_utc(self.fetched.get(timeframe))
        if at is not None and at > self.now:
            errors.append("fetch-time-in-future")
        if self.source == "hyperliquid":
            seconds = _SECONDS[timeframe]
            heartbeat = None
            if timeframe == "1w":
                for tf in ("15m", "1h", "4h", "1d"):
                    lower = self.frames.get(tf)
                    if lower is not None and not lower.empty:
                        candidate = as_utc(lower["timestamp"].iloc[-1])
                        if heartbeat is None or candidate > heartbeat[0]:
                            heartbeat = (candidate, _SECONDS[tf])
            stale = self.now >= last + pd.Timedelta(seconds=seconds + 900 if timeframe == "1w" else seconds * 2)
            if heartbeat is not None:
                stale = stale or self.now >= heartbeat[0] + pd.Timedelta(seconds=heartbeat[1] * 2)
            partial = self.now < last + pd.Timedelta(seconds=seconds)
            gaps = bool((df["timestamp"].diff().dropna() > pd.Timedelta(seconds=seconds)).any())
        elif self.source == "lse" and self.info.cash_calendar == "XNYS":
            daily = self.frames.get("1d")
            reference = None if daily is None or daily.empty else daily["timestamp"].iloc[-1]
            try:
                stale = equities_calendar.bar_is_stale(reference, self.now)
                partial = equities_calendar.bar_is_partial(reference, self.now, timeframe)
            except Exception:
                stale, partial = False, None
                errors.append("calendar-coverage-unavailable")
            gaps = False
        elif self.source == "ecb":
            daily = self.frames.get("1d")
            reference = None if daily is None or daily.empty else as_utc(daily["timestamp"].iloc[-1])
            expected = reference_fixing_at(self.now).tz_convert("Europe/Brussels").date()
            stale = False
            partial, gaps = None, False
            if reference is None or reference.date() < expected:
                errors.append("reference-fixing-freshness-unknown")
        else:
            stale, partial, gaps = False, None, False
            errors.append("source-clock-unknown")
        return dict(stale=bool(stale), is_partial=partial, errors=errors, gaps=gaps)


def _secondary(ticker, now, synthetic=False):
    frames, fetched = {}, {}
    source = SYNTHETIC.get(ticker) if synthetic else "lse"
    if synthetic and source is None:
        return None
    for tf in ("1d", "1w"):
        df, at = lse_adapter.read_cache_pair(ticker, tf, SYNTHETIC_ROOT if synthetic else lse_adapter.CACHE_DIR)
        if df is not None and not df.empty:
            frames[tf], fetched[tf] = df, at
    batches = {df.attrs.get("batch_identity") for df in frames.values()}
    if None in batches or len(batches) != 1:
        fetched = {tf: None for tf in frames}
    # Runtime import avoids initialization cycles: refresh owns this evidence.
    from api.data.equities_refresh import source_outcome
    outcome = source_outcome(ticker, source)
    return TickerSnapshot(ticker, source, frames, fetched, source_info(ticker, source, supported_timeframes=["1d", "1w"]), {tf: dict(outcome) for tf in ("1d", "1w")}, now)

def read_ticker(ticker, now=None):
    """Select once for all consumers; a single failed interval never splices sources."""
    ticker = ticker.strip().upper()
    now = as_utc(lse_adapter._now() if now is None else now)
    if not TICKER_RE.fullmatch(ticker):
        return TickerSnapshot(ticker, None, {}, {}, source_info(ticker), {}, now, listing_error="invalid-ticker")
    with native.ticker_lock(ticker):
        meta, frames = native.capture(ticker)
        primary = TickerSnapshot(ticker, "hyperliquid" if meta else None, frames,
            {tf: value.get("last_success") for tf, value in meta.get("intervals", {}).items()},
            SourceInfo.model_validate(meta["instrument"]) if meta.get("instrument") else source_info(ticker), meta.get("intervals", {}), now, listing_error=meta.get("listing_error"))
        usable = [tf for tf, df in frames.items() if not df.empty]
        if usable and not meta.get("listing_error") and any(not primary.facts(tf)["stale"] for tf in usable):
            return primary
        alternatives = [_secondary(ticker, now), _secondary(ticker, now, True)]
        for alternative in alternatives:
            if alternative is not None and alternative.frames and not alternative.facts("1d")["stale"]:
                return alternative
        retained = [snapshot for snapshot in (primary, *alternatives) if snapshot is not None and any(not df.empty for df in snapshot.frames.values())]
        if retained:
            return max(retained, key=lambda snapshot: max(df["timestamp"].iloc[-1] for df in snapshot.frames.values() if not df.empty))
        return primary


def read_cached(ticker, timeframe, now=None):
    return read_ticker(ticker, now).read(timeframe)


def refresh_synthetic(ticker, now=None, client=None):
    now = as_utc(lse_adapter._now() if now is None else now)
    empty = pd.DataFrame(columns=lse_adapter.OHLCV_COLUMNS)
    if ticker not in SYNTHETIC:
        return lse_adapter.EquityOhlcvResult(ticker, "1d", empty, "bad_symbol", "unknown-ticker")
    try:
        daily = equities_dxy.fetch_dxy_daily(now, client)
        daily = lse_adapter.audited_daily(
            ticker, daily, now, provider=SYNTHETIC[ticker], root=SYNTHETIC_ROOT, subsource=f"{ticker}/{SYNTHETIC[ticker]}/1d"
        )
        if daily is None:
            return lse_adapter.EquityOhlcvResult(ticker, "1d", empty, "unavailable", "bad-payload", source=SYNTHETIC[ticker], caveats=list(SYNTHETIC_CAVEATS))
        weekly = ccxt_adapter._derive_weekly_from_daily(daily, SYNTHETIC[ticker])
        batch = uuid4().hex
        with native.ticker_lock(ticker):
            for tf, df in (("1d", daily), ("1w", weekly)):
                lse_adapter._write_cache(ticker, tf, df, now, SYNTHETIC_ROOT, {"source": SYNTHETIC[ticker], "batch_identity": batch})
        return lse_adapter.EquityOhlcvResult(ticker, "1d", daily, "ok", "fetched", source=SYNTHETIC[ticker], caveats=list(SYNTHETIC_CAVEATS))
    except Exception:
        return lse_adapter.EquityOhlcvResult(ticker, "1d", empty, "unavailable", "network-error", source=SYNTHETIC[ticker], caveats=list(SYNTHETIC_CAVEATS))

