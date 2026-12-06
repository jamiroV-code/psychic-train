"""Cache-only observations for configurable direction inputs; never acquires data."""
from __future__ import annotations

from datetime import datetime, timezone
import math

import pandas as pd

from api.analytics.indicators.rsi import compute_rsi
from api.data import cache, liqtide_adapter
from api.data.direction_store import digest
from api.analytics.htf_view import direction_observation

PERIODS = {
    '1d': ('D', 'Daily UTC', ['ltf'], 3),
    '1w': ('W-SUN', 'Weekly UTC · Monday–Sunday', ['mtf'], 10),
    '1m': ('M', 'Monthly UTC', ['cycle', 'htf'], 40),
    '1q': ('Q-DEC', 'Calendar quarter UTC', ['cycle', 'htf'], 110),
    '1y': ('Y-DEC', 'Calendar year UTC', ['cycle', 'htf'], 380),
}


def utc_today():
    return pd.Timestamp(datetime.now(timezone.utc)).normalize()


def _daily(symbol, today):
    frame = cache.read_ohlcv(symbol, '1d')
    if frame.empty:
        return frame
    frame = frame.copy()
    frame['timestamp'] = pd.to_datetime(frame['timestamp'], utc=True, errors='raise')
    if frame['timestamp'].isna().any() or frame['timestamp'].duplicated().any():
        raise ValueError('Ambiguous daily source timestamps')
    frame = frame[frame['timestamp'] < today].sort_values('timestamp')
    valid = frame['timestamp'].eq(frame['timestamp'].dt.normalize())
    for column in ('open', 'high', 'low', 'close'):
        values = pd.to_numeric(frame[column], errors='coerce')
        valid &= values.map(lambda value: math.isfinite(value) and value > 0)
    return frame.loc[valid]


def closed_bars(daily, period, today):
    """Aggregate only complete periods with every expected daily candle present."""
    if daily.empty:
        return pd.DataFrame(columns=['close', 'period', 'date', 'origin'])
    periods = daily['timestamp'].dt.tz_localize(None).dt.to_period(PERIODS[period][0])
    if period == '1d':
        bars = pd.DataFrame({'close': daily['close'].to_numpy(), 'period': periods.to_numpy(),
                             'date': daily['timestamp'].dt.strftime('%Y-%m-%d').to_numpy(),
                             'origin': daily['source'].astype(str).to_numpy()}).set_index('period')
    else:
        groups = daily.groupby(periods, sort=True)
        bars = groups.agg(close=('close', 'last'), count=('timestamp', 'size'),
                          first=('timestamp', 'min'), last=('timestamp', 'max'),
                          origin=('source', lambda s: ', '.join(sorted(set(s.astype(str))))))
        start = bars.index.start_time.tz_localize('UTC')
        end = (bars.index.end_time.normalize() + pd.Timedelta(days=1)).tz_localize('UTC')
        complete = ((end <= today) & (bars['count'].to_numpy() == (end - start).days)
                    & (bars['first'].to_numpy() == start.to_numpy())
                    & (bars['last'].to_numpy() == (end - pd.Timedelta(days=1)).to_numpy()))
        bars = bars.loc[complete].copy()
        bars['date'] = bars['last'].dt.strftime('%Y-%m-%d')
    # Indicators must not bridge an omitted/incomplete period.
    if not bars.empty:
        ordinals = bars.index.asi8
        breaks = (ordinals[1:] - ordinals[:-1] != 1).nonzero()[0]
        if len(breaks):
            bars = bars.iloc[int(breaks[-1]) + 1:]
    bars.index.name = 'period'
    return bars.reset_index()[['close', 'period', 'date', 'origin']]


def _observation(identifier, label, period, unit, transform, value, date, source, today, reason=None, evidence=None, required_period_end=None):
    age = (today.date() - pd.Timestamp(date).date()).days if date else None
    status = 'unavailable' if value is None else 'stale' if age > PERIODS[period][3] else 'ok'
    if value is not None and required_period_end is not None and date != required_period_end:
        status = 'unavailable'
        reason = 'Latest completed calendar period is incomplete or absent; the dated prior observation is display-only'
    result = dict(id=identifier, label=label, period=period, period_label=PERIODS[period][1],
                  lanes=PERIODS[period][2], unit=unit, transform=transform, value=value,
                  data_day=date, source=source, source_version='closed-cache-v1', status=status,
                  staleness_limit_days=PERIODS[period][3],
                  reason=reason if status == 'unavailable' else 'Source observation is stale' if status == 'stale' else None)
    result['token'] = digest({**result, 'evidence': evidence})
    return result


def build_catalogue(today=None):
    cut = datetime.now(timezone.utc) if today is None else pd.Timestamp(today).to_pydatetime()
    today = utc_today() if today is None else pd.Timestamp(today).tz_convert('UTC').normalize()
    result = []
    frames = {}
    errors = {}
    for symbol in ('BTC', 'ETH'):
        try:
            frames[symbol] = _daily(symbol, today)
        except Exception:
            frames[symbol] = pd.DataFrame()
            errors[symbol] = 'Cached daily source is unreadable or ambiguous'
    for period in PERIODS:
        bars = closed_bars(frames['BTC'], period, today)
        n = len(bars)
        date = bars['date'].iloc[-1] if n else None
        source = f"Cached BTC OHLCV · {bars['origin'].iloc[-1]}" if n else 'Cached BTC OHLCV'
        close = float(bars['close'].iloc[-1]) if n else None
        previous = float(bars['close'].iloc[-2]) if n > 1 else None
        rsi = compute_rsi(bars[['close']], length=14) if n >= 15 else None
        rsi_value = float(rsi.iloc[-1]) if rsi is not None and math.isfinite(rsi.iloc[-1]) else None
        mean = float(bars['close'].iloc[-12:].mean()) if n >= 12 else None
        features = (
            ('close', 'BTC close', 'USD', 'Last close of a complete calendar period', close),
            ('change', 'BTC period change', '%', '100 × (closed close / previous closed close − 1)', (close / previous - 1) * 100 if previous else None),
            ('sma12', 'BTC distance from SMA 12', '%', '100 × (closed close / 12-period simple mean − 1)', (close / mean - 1) * 100 if mean else None),
            ('rsi14', 'BTC RSI 14', 'RSI', 'Existing Wilder RSI implementation on consecutive complete periods', rsi_value),
        )
        evidence = bars[['close', 'date', 'origin']].to_dict('records')
        for key, label, unit, transform, value in features:
            result.append(_observation(f'btc.{period}.{key}', label, period, unit, transform, value, date, source, today,
                                       errors.get('BTC', 'Insufficient consecutive complete periods'), evidence,
                                       (today.tz_localize(None).to_period(PERIODS[period][0]) - 1).end_time.date().isoformat()))
    btc = closed_bars(frames['BTC'], '1w', today)
    eth = closed_bars(frames['ETH'], '1w', today)
    aligned = btc.merge(eth, on='date', suffixes=('_btc', '_eth'))
    last = aligned.iloc[-1] if not aligned.empty else None
    result.append(_observation('ethbtc.1w.ratio', 'ETH / BTC closed ratio', '1w', 'BTC per ETH',
                               'ETH weekly close / BTC weekly close; both weeks complete',
                               float(last['close_eth'] / last['close_btc']) if last is not None else None,
                               str(last['date']) if last is not None else None, 'Cached ETH and BTC OHLCV', today,
                               errors.get('ETH', 'No aligned complete week'),
                               None if last is None else [float(last['close_eth']), float(last['close_btc'])],
                               (today.tz_localize(None).to_period('W-SUN') - 1).end_time.date().isoformat()))
    try:
        history = liqtide_adapter.read_history_series()
        archive_error = None
    except Exception:
        history = pd.DataFrame()
        archive_error = 'Archived liquidity history is unreadable'
    for key, label, period, unit in (
        ('net_liquidity', 'Net liquidity', '1m', 'USD'),
        ('dollar', 'Dollar index', '1m', 'index'),
        ('stables', 'Stablecoin supply', '1m', 'USD'),
        ('btc_dom', 'BTC dominance', '1w', '%'),
    ):
        bucket = (today.tz_localize(None).to_period(PERIODS[period][0]) - 1)
        cutoff = bucket.end_time.normalize().tz_localize('UTC')
        selected = pd.DataFrame()
        if not history.empty:
            selected = history[history['series_key'] == key].copy()
            selected['stamp'] = pd.to_datetime(selected['date'], utc=True, errors='coerce')
            selected = selected[(selected['stamp'] <= cutoff) & (selected['stamp'] >= bucket.start_time.tz_localize('UTC'))]
            finite = pd.to_numeric(selected['value'], errors='coerce').map(math.isfinite).astype(bool)
            selected = selected.loc[finite].sort_values('stamp')
        row = selected.iloc[-1] if not selected.empty else None
        result.append(_observation(f'liqtide.{period}.{key}', label, period, unit,
                                   'Latest actual source observation inside the last closed period; never interpolated',
                                   float(row['value']) if row is not None else None,
                                   row['stamp'].date().isoformat() if row is not None else None,
                                   f'LiqTide archived metrics.{key} history · upstream observation dates', today,
                                   archive_error or 'No archived source observation in the last closed period'))
    result.append(direction_observation(cut=cut))
    return result
