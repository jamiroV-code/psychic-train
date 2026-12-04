"""Independent HTF evidence: causal windows, explicit gaps, no direction verdicts.

All calculations are Python-only. HTTP, persistence and owner decisions are outside
this module. Revised-history replay is not an as-published performance backtest.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from datetime import datetime, timedelta, timezone
import math

import exchange_calendars as xc
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

from api.analytics.indicators.rsi import compute_rsi
from api.data.direction_store import digest
from api.models.htf import HtfDataset

SOURCE_ID = 'justowling_htf_bottom_evidence'
ALGORITHM = 'justowling-htf-bottom-evidence-v1'
ORIGIN = pd.Timestamp('2010-07-18')
ETF_ORIGIN = '2024-01-11'
# These weights are a declared independent design choice, not inherited validity.
DEFINITIONS = (
    ('mvrv', 'MVRV', .93, 'multiple', 'Provider-native oracle valuation; not ETF-adjusted MVRV.'),
    ('puell', 'Puell multiple', .70, 'multiple', 'Bitview rolling block-window subsidy value; excludes fees.'),
    ('realized_loss_pressure', 'Realized loss pressure', .70, 'proxy', 'Loss normalized by positive realized-cap changes, not external capital inflow.'),
    ('lth_loss_share_150d', 'Long-term-holder loss share · 150d', .40, '% of 150d cohort', '150-day LTH cohort, not the conventional 155-day definition.'),
    ('reserve_risk', 'Reserve Risk', .20, 'ratio', 'Provider-native price / HODL bank; undefined bank is unavailable.'),
    ('supply_loss_share', 'Supply in loss', .93, '% of BTC supply', 'BTC-weighted supply share, not a UTXO-count percentage.'),
    ('mining_pressure_proxy', 'Mining pressure proxy', .70, 'proxy', 'Difficulty/revenue-pressure rank; not USD mining cost or profitability.'),
    ('technical_structure', 'Technical structure', .85, 'normalized evidence', 'Closed weekly RSI, monthly RSI and weekly price / EMA200; all required.'),
    ('etf_flow_proxy', 'Reported ETF flow proxy', .40, 'estimated USD / session', 'Reported BTC-flow proxy; estimated USD; revisable; fund completeness unverified.'),
    ('etf_flow_price_proxy', 'ETF flow-weighted price proxy', .65, 'USD proxy', 'Positive-net-flow-weighted price; not actual investor cost basis, holdings or P&L.'),
    ('pi_ratio', 'Pi price ratio', .70, 'ratio', 'EMA150 / (0.745 × SMA471), no future low or cross-only event.'),
    ('previous_halving_high', 'Previous halving-epoch high', .50, 'ratio', 'Complete previous epoch closing high, not a hindsight bull-market top.'),
    ('closing_drawdown', 'Closing-price drawdown', .40, 'fraction', 'Current daily fixing / running closing ATH − 1; not intraday deepest trough.'),
    ('financial_stress_ofr', 'Financial stress · OFR', .40, 'index peak', 'Official OFR FSI, not NFCI; 126-session required window includes actual extra holiday rows.'),
    ('ath_age', 'Age of closing ATH', .50, 'days', 'Strictly higher close resets age; equal closes do not.'),
    ('halving_calendar_prior', 'Halving calendar prior', .20, 'days since halving', 'Declared 1,458-day calendar heuristic, not observed market evidence or a forecast.'),
)
CRYPTO = ('price', 'mvrv', 'puell_multiple', 'supply_in_loss_share', 'lth_supply_in_loss_share',
          'reserve_risk', 'realized_loss_cumulative', 'realized_cap', 'subsidy_cumulative', 'fees_cumulative', 'difficulty')
MANIFEST = dict(algorithm=ALGORITHM, revision=1, weights=[(r[0], r[2]) for r in DEFINITIONS],
                daily_rank=[1460, 365, .90], weekly_rank=[208, 52, .90], monthly_rank=[48, 12, .90],
                loss=[7, 365, 30, 10000], mining=[90, .45], technical=[14, 200, .35, .15, .5],
                etf=[10, 126, 'negative-tanh', 'symmetric-positive-flow-price'], pi=[150, .745, 471],
                stress=[126, 504, 252, .90], halving=[1458, [[0,-1],[.45,-1],[.60,1],[.75,1],[.90,-1],[1,-1]]],
                calendar='exchange_calendars-4.13.3/XNYS', federal_calendar=pd.__version__,
                origin='2010-07-18', rank='prior-only-exact-midrank', ema='SMA-seed-reset-gaps',
                rsi='pandas-ta-classic-0.8.32/contiguous-Wilder',
                clocks='T(D)=D+1/12:30Z;ETF=next-XNYS-close+1m;OFR=third-federal-business-day/00Z',
                stale='crypto:2-calendar-days;ETF/OFR:second-XNYS-predecessor-of-latest-due')


def instant(value=None):
    value = datetime.now(timezone.utc) if value is None else pd.Timestamp(value).to_pydatetime()
    if value.tzinfo is None:
        raise ValueError('Evaluation cut must be timezone-aware')
    return value.astimezone(timezone.utc)


def _finite(value):
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_)) and math.isfinite(value)


def ema(values, length):
    out = np.full(len(values), np.nan, dtype=float)
    count, total, previous = 0, 0.0, None
    for i, value in enumerate(values.to_numpy(dtype=float)):
        if not math.isfinite(value):
            count, total, previous = 0, 0.0, None
            continue
        count += 1
        if count <= length:
            total += value
            if count == length:
                previous = total / length
        else:
            previous = 2 / (length+1) * value + (1-2/(length+1)) * previous
        if previous is not None:
            out[i] = previous
    return pd.Series(out, index=values.index)


def normalized(raw, eligibility, *, window=1460, minimum=365, lower=False):
    """Fixed expected positions, never the last surviving non-null observations."""
    out = np.full(len(raw), np.nan, dtype=float)
    values = raw.to_numpy(dtype=float)
    eligible = int(raw.index.searchsorted(pd.Timestamp(eligibility)))
    for i in range(eligible, len(values)):
        current = values[i]
        if not math.isfinite(current):
            continue
        lo = max(eligible, i-window)
        prior = values[lo:i]
        n = int(np.isfinite(prior).sum())
        if n < minimum or n < .90 * (i-lo):
            continue
        p = (int(np.count_nonzero(prior < current)) + .5 * int(np.count_nonzero(prior == current))) / n
        out[i] = (1-2*p) if lower else (2*p-1)
    return pd.Series(out, index=raw.index)


def closed_features(price, cadence):
    frequency = 'W-SUN' if cadence == 'weekly' else 'ME'
    groups = price.resample(frequency)
    count, closes = groups.count(), groups.last()
    expected = pd.Series(7, index=closes.index) if cadence == 'weekly' else pd.Series(closes.index.days_in_month, index=closes.index)
    closes = closes.where(count == expected)
    closes = closes[closes.index <= price.index[-1]]
    rsi = pd.Series(np.nan, index=closes.index, dtype=float)
    good = closes.notna().to_numpy()
    start = 0
    while start < len(closes):
        if not good[start]:
            start += 1
            continue
        end = start + 1
        while end < len(closes) and good[end]:
            end += 1
        if end-start >= 15:
            segment = compute_rsi(pd.DataFrame({'close': closes.iloc[start:end].to_numpy()}), length=14)
            if segment is not None:
                rsi.iloc[start:end] = segment.to_numpy(dtype=float)
        start = end
    return closes, rsi


def combine_factors(components, expected_weight):
    applicable = [c for c in components if c['status'] != 'not_applicable']
    if not applicable or any(c['status'] != 'ok' or c['value'] is None for c in applicable):
        return None
    return 50*(1+math.fsum(c['weight']*c['value'] for c in applicable)/expected_weight)


class EvidenceEngine:
    """Prepare each historical feature once; score_history does not rebuild bars."""

    def __init__(self, dataset, *, basis='modeled_lag', cut=None, end_day=None):
        if basis not in ('first_seen', 'modeled_lag'):
            raise ValueError('Unknown availability basis')
        self.dataset, self.basis, self.cut = dataset, basis, instant(cut)
        last = max((d for s in dataset.series.values() for d in s.values), default=ORIGIN.date().isoformat())
        self.end = pd.Timestamp(end_day or last)
        self.end = max(self.end, ORIGIN)
        self.days = pd.date_range(ORIGIN, self.end, freq='D')
        self.empty = pd.Series(np.nan, index=self.days, dtype=float)
        self.inputs = {}
        for key, source in dataset.series.items():
            filtered = {}
            for day, value in source.values.items():
                if not _finite(value) or day in source.issues:
                    continue
                if key not in ('ofr', 'etf_flow_btc') and (value <= 0 if key in ('price', 'mvrv', 'puell_multiple', 'reserve_risk', 'realized_cap', 'difficulty') else value < 0):
                    continue
                if key in ('supply_in_loss_share', 'lth_supply_in_loss_share') and value > 100:
                    continue
                if self.basis == 'first_seen':
                    seen = source.first_seen.get(day)
                    if seen is None or instant(seen) > self.cut:
                        continue
                filtered[pd.Timestamp(day)] = float(value)
            self.inputs[key] = pd.Series(filtered, dtype=float).sort_index()
            self.inputs[key].index = pd.DatetimeIndex(self.inputs[key].index).as_unit('ns')
        # Serialize each dated value once. Historical binding keeps identical
        # ordered JSON semantics without formatting the same dates per score.
        self.value_records = {key: [(d.strftime('%Y-%m-%d'), float(v)) for d,v in observed.items()]
                              for key,observed in self.inputs.items()}
        self.value_dates = {key: [row[0] for row in rows] for key,rows in self.value_records.items()}
        self.price = self.daily('price')
        calendar_end = (self.end + pd.Timedelta(days=40)).date().isoformat()
        self.calendar = xc.get_calendar('XNYS', start='1999-01-01', end=calendar_end)
        self.sessions = self.calendar.sessions.tz_localize(None) if self.calendar.sessions.tz is not None else self.calendar.sessions
        self.sessions = self.sessions.as_unit('ns')
        self.session_days = [d.strftime('%Y-%m-%d') for d in self.sessions]
        self.closes = {d.strftime('%Y-%m-%d'): pd.Timestamp(self.calendar.session_close(d)).to_pydatetime() for d in self.calendar.sessions}
        federal = USFederalHolidayCalendar().holidays(start='1999-01-01', end=calendar_end)
        self.federal = set(federal.strftime('%Y-%m-%d'))
        self.release_cache = {}
        self.due_times = {}
        self.reported_times = {}
        self.halvings = sorted(pd.Timestamp(v).tz_convert('UTC').tz_localize(None).normalize() for v in dataset.halvings.values())
        self.raw, self.ranked = {}, {}
        self.etf_measurements = {}
        self.etf_reasons = {}
        self._daily_features()
        self.week, weekly_rsi = closed_features(self.price, 'weekly')
        self.month, monthly_rsi = closed_features(self.price, 'monthly')
        first_week = ORIGIN + pd.Timedelta(days=7)  # Origin is Sunday; first complete week ends July 25.
        first_month = pd.Timestamp('2010-08-31')
        self.week_rsi_rank = normalized(weekly_rsi, first_week + pd.Timedelta(weeks=14), window=208, minimum=52, lower=True)
        self.month_rsi_rank = normalized(monthly_rsi, first_month + pd.offsets.MonthEnd(14), window=48, minimum=12, lower=True)
        week_ratio = self.week / ema(self.week, 200)
        self.week_ratio_rank = normalized(week_ratio, first_week + pd.Timedelta(weeks=199), window=208, minimum=52, lower=True)
        self.ofr = self.inputs.get('ofr', pd.Series(dtype=float, index=pd.DatetimeIndex([])))
        self.ofr_dates = self.ofr.index.strftime('%Y-%m-%d').tolist()
        self.ofr_values = self.ofr.to_numpy(dtype=float)
        ofr_source = dataset.series.get('ofr')
        self.ofr_invalid = sorted(d for d in (ofr_source.values if ofr_source else {}) if pd.Timestamp(d) not in self.ofr.index)
        required = self.ofr.reindex(self.sessions).to_numpy(dtype=float)
        self.ofr_missing_prefix = np.concatenate(([0], np.cumsum(~np.isfinite(required))))
        self.ofr_peaks = self._stress_peaks()
        self.ofr_peaks.index = self.ofr_peaks.index.as_unit('ns')

    def daily(self, key):
        return self.inputs.get(key, self.empty).reindex(self.days)

    def _put(self, identifier, raw, eligibility=ORIGIN, *, lower=False):
        self.raw[identifier] = raw
        self.ranked[identifier] = normalized(raw, eligibility, lower=lower)

    def _daily_features(self):
        for identifier, key, lower in (
            ('mvrv', 'mvrv', True), ('puell', 'puell_multiple', True),
            ('lth_loss_share_150d', 'lth_supply_in_loss_share', False),
            ('reserve_risk', 'reserve_risk', True), ('supply_loss_share', 'supply_in_loss_share', False)):
            self._put(identifier, self.daily(key), lower=lower)
        loss = self.daily('realized_loss_cumulative').diff()
        loss = loss.where(loss >= 0)
        cap_change = self.daily('realized_cap').diff()
        inflow = cap_change.clip(lower=0).rolling(365, min_periods=365).sum()
        intensity = 10000 * loss.rolling(7, min_periods=7).mean() / inflow.where(inflow > 0)
        members = pd.concat([intensity.shift(j) * (1-j/30) for j in range(30)], axis=1)
        pressure = members.max(axis=1).where(members.count(axis=1) == 30)
        self._put('realized_loss_pressure', pressure, ORIGIN + pd.Timedelta(days=394))
        subsidy = self.daily('subsidy_cumulative').diff()
        fees = self.daily('fees_cumulative').diff()
        revenue = (subsidy.where(subsidy >= 0) + fees.where(fees >= 0)).rolling(90, min_periods=90).mean()
        difficulty = self.daily('difficulty').rolling(90, min_periods=90).mean()
        self._put('mining_pressure_proxy', self.price * revenue / difficulty.where(difficulty > 0).pow(.45), ORIGIN + pd.Timedelta(days=90), lower=True)
        self._put('pi_ratio', ema(self.price, 150) / (.745 * self.price.rolling(471, min_periods=471).mean()), ORIGIN + pd.Timedelta(days=470), lower=True)
        complete = self.price.notna().cummin()
        ath = self.price.cummax().where(complete)
        ages, high, high_day = [], None, None
        for day, value in self.price.items():
            if not complete.loc[day]:
                ages.append(np.nan)
                continue
            if high is None or value > high:
                high, high_day = value, day
            ages.append(float((day-high_day).days))
        self._put('closing_drawdown', self.price/ath-1, lower=True)
        self._put('ath_age', pd.Series(ages, index=self.days, dtype=float))
        previous = pd.Series(np.nan, index=self.days, dtype=float)
        for i, event in enumerate(self.halvings):
            begin = ORIGIN if i == 0 else self.halvings[i-1]
            epoch = self.price.loc[begin:event-pd.Timedelta(days=1)]
            expected = max(0, (event-begin).days)
            if expected == 0 or len(epoch) != expected or epoch.isna().any():
                continue
            end = self.halvings[i+1]-pd.Timedelta(days=1) if i+1 < len(self.halvings) else self.end
            previous.loc[event:end] = self.price.loc[event:end] / float(epoch.max())
        self._put('previous_halving_high', previous, self.halvings[0] if self.halvings else self.end+pd.Timedelta(days=1), lower=True)

    def _stress_peak(self, day):
        day = pd.Timestamp(day).strftime('%Y-%m-%d')
        end = bisect_right(self.session_days, day)
        if end < 126 or self.ofr_missing_prefix[end] != self.ofr_missing_prefix[end-126]:
            return np.nan
        start = self.session_days[end-126]
        bad = bisect_left(self.ofr_invalid, start)
        if bad < len(self.ofr_invalid) and self.ofr_invalid[bad] <= day:
            return np.nan
        lo, hi = bisect_left(self.ofr_dates, start), bisect_right(self.ofr_dates, day)
        return float(self.ofr_values[lo:hi].max()) if hi > lo else np.nan

    def _stress_peaks(self):
        dates = self.sessions[(self.sessions >= pd.Timestamp('2000-01-03')) & (self.sessions <= self.end)]
        return pd.Series({d: self._stress_peak(d) for d in dates}, dtype=float)

    def _modeled(self, key, day):
        cache_key = (key, day)
        if cache_key in self.release_cache:
            return self.release_cache[cache_key]
        if key == 'etf_flow_btc':
            pos = bisect_right(self.session_days, day)
            value = (self.closes[self.session_days[pos]] + timedelta(minutes=1)
                     if pos < len(self.session_days) else datetime.max.replace(tzinfo=timezone.utc))
        else:
            value = pd.Timestamp(day).to_pydatetime().replace(tzinfo=timezone.utc)
            remaining = 3
            while remaining:
                value += timedelta(days=1)
                if value.weekday() < 5 and value.date().isoformat() not in self.federal:
                    remaining -= 1
        self.release_cache[cache_key] = value
        return value

    def released(self, key, day, cut):
        if self.basis == 'modeled_lag':
            return self._modeled(key, day) <= cut
        source = self.dataset.series.get(key)
        seen = source.first_seen.get(day) if source else None
        return seen is not None and instant(seen) <= cut

    def released_day(self, key, day, cut):
        source = self.dataset.series.get(key)
        if source is None:
            return None, 'Source observations are absent'
        if key not in self.due_times:
            self.due_times[key] = [self._modeled(key, s) for s in self.session_days]
        due_end = min(bisect_right(self.session_days, day), bisect_right(self.due_times[key], cut))
        if due_end == 0:
            return None, 'No expected publication is due yet'
        floor_pos = due_end-3
        if floor_pos < 0:
            return None, 'Insufficient publication calendar history'
        floor = self.session_days[floor_pos]
        # Invalid/partial new rows remain selectable, so they cannot disappear
        # behind an older valid row. Their required windows fail explicitly.
        if self.basis == 'modeled_lag':
            if key not in self.reported_times:
                dates = sorted(source.values)
                self.reported_times[key] = (dates, [self._modeled(key, d) for d in dates])
            dates, releases = self.reported_times[key]
            end = min(bisect_right(dates, day), bisect_right(releases, cut))
            selected = dates[end-1] if end else None
        else:
            eligible = [d for d in source.values if d <= day and self.released(key, d, cut)]
            selected = max(eligible) if eligible else None
        if selected is None:
            return None, 'No release was available at this evaluation cut'
        if selected < floor:
            return selected, 'Latest released observation is stale'
        return selected, None

    def etf(self, day, cut):
        selected, reason = self.released_day('etf_flow_btc', day, cut)
        if reason:
            return None, None, selected, reason
        pos = bisect_right(self.session_days, selected)
        if selected not in self.closes:
            return None, None, selected, 'Reported ETF date is not an expected XNYS session'
        expected = self.sessions[max(0,pos-136):pos]
        flows = self.inputs.get('etf_flow_btc', pd.Series(dtype=float)).reindex(expected).to_numpy(dtype=float)
        prices = self.price.reindex(expected).to_numpy(dtype=float)
        seen = np.array([self.released('etf_flow_btc', d.strftime('%Y-%m-%d'), cut) for d in expected])
        valid = np.isfinite(flows) & np.isfinite(prices) & seen
        flow, price, m, entry = None, None, None, None
        flow_reason, price_reason = None, None
        if pos < 136 or not valid.all():
            flow_reason = 'Flow proxy requires 136 complete, released reported sessions and same-session prices'
        else:
            usd = flows*prices
            a, m = float(np.abs(usd[:126]).mean()), float(usd[126:].mean())
            flow = -math.tanh(m/a) if a > 0 else 0.0 if m == 0 else None
            if flow is None:
                flow_reason = 'Nonzero target flow with zero reference magnitude'
        if pos < 126 or not valid[-126:].all():
            price_reason = 'Price proxy independently requires 126 complete, released reported sessions and prices'
        else:
            q = np.maximum(flows[-126:], 0)
            total = float(q.sum())
            if total > 0:
                entry = float(np.dot(q, prices[-126:])/total)
                current = float(prices[-1])
                price = (entry-current)/(entry+current)
            else:
                price_reason = 'No positive reported net flow in the 126-session price window'
        self.etf_measurements[(day,cut)] = (m,entry)
        self.etf_reasons[(day,cut)] = (flow_reason,price_reason)
        return flow, price, selected, None

    def stress(self, day, cut):
        selected, reason = self.released_day('ofr', day, cut)
        if reason:
            return None, None, selected, reason
        value = self._stress_peak(pd.Timestamp(selected))
        pos = self.sessions.searchsorted(pd.Timestamp(selected), side='left')
        # Mathematical first peak: 126 actual expected sessions from OFR origin.
        origin_pos = self.sessions.searchsorted(pd.Timestamp('2000-01-03')) + 125
        expected = self.sessions[max(origin_pos,pos-504):pos]
        reference = self.ofr_peaks.reindex(expected).to_numpy(dtype=float)
        n = int(np.isfinite(reference).sum())
        if not math.isfinite(value) or n < 252 or n < .90 * len(expected):
            return None, value if math.isfinite(value) else None, selected, 'Incomplete OFR peak/reference windows'
        p = (int(np.count_nonzero(reference < value))+.5*int(np.count_nonzero(reference == value)))/n
        return 2*p-1, value, selected, None

    def score(self, day, cut):
        day = str(day)[:10] if day is not None else None
        cut = instant(cut)
        stamp = pd.Timestamp(day) if day else None
        full = day is None or day >= ETF_ORIGIN
        expected_weight = 9.16 if full else 8.11
        components, selected_days = [], {}
        def scalar(series, at):
            value = series.get(at, np.nan)
            return float(value) if _finite(value) else None
        for identifier, label, weight, unit, description in DEFINITIONS:
            value, raw, at, reason = None, None, day, None
            measurement_dates = {}
            status = 'insufficient'
            if not full and identifier.startswith('etf_'):
                status, reason = 'not_applicable', 'US spot ETF aggregate did not exist before 2024-01-11'
            elif stamp is None:
                reason = 'No common finalized crypto data day is retained'
            elif identifier in self.ranked:
                raw = scalar(self.raw[identifier], stamp)
                value = scalar(self.ranked[identifier], stamp)
                if value is not None and identifier == 'previous_halving_high' and raw > 1.3:
                    value, reason = 0.0, 'Outside prior-high context; explicit neutral after rank warmup'
            elif identifier == 'technical_structure':
                w = (stamp.to_period('W-SUN').end_time.normalize())
                if w > stamp:
                    w -= pd.Timedelta(weeks=1)
                m = stamp.to_period('M').end_time.normalize()
                if m > stamp:
                    m = (stamp.to_period('M')-1).end_time.normalize()
                terms = [scalar(self.week_rsi_rank,w), scalar(self.month_rsi_rank,m), scalar(self.week_ratio_rank,w)]
                measurement_dates = {'weekly': w.strftime('%Y-%m-%d'), 'monthly': m.strftime('%Y-%m-%d')}
                at = min(measurement_dates.values())
                if all(v is not None for v in terms):
                    value = .35*terms[0]+.15*terms[1]+.50*terms[2]
                else:
                    reason = 'Latest expected closed weekly/monthly period or its contiguous warmup/reference is incomplete'
            elif identifier.startswith('etf_'):
                flow, price, at, reason = self.etf(day, cut)
                value = flow if identifier == 'etf_flow_proxy' else price
                raw = self.etf_measurements.get((day, cut), (None, None))[0 if identifier == 'etf_flow_proxy' else 1]
                if reason is None:
                    reason = self.etf_reasons.get((day,cut), (None,None))[0 if identifier == 'etf_flow_proxy' else 1]
                selected_days['etf_flow_btc'] = at
                if value is None and reason is None:
                    reason = 'ETF normalization denominator is zero/undefined'
            elif identifier == 'financial_stress_ofr':
                value, raw, at, reason = self.stress(day, cut)
                selected_days['ofr'] = at
            elif identifier == 'halving_calendar_prior':
                prior = [h for h in self.halvings if h <= stamp]
                if prior:
                    raw = float((stamp-prior[-1]).days)
                    value = float(np.interp(min(raw/1458,1), [0,.45,.60,.75,.90,1], [-1,-1,1,1,-1,-1]))
            if value is not None:
                if not math.isfinite(value) or not -1.000000000001 <= value <= 1.000000000001:
                    raise ValueError('Component escaped its finite normalized range')
                status = 'ok'
            elif status != 'not_applicable':
                reason = reason or 'Required valid observations, complete seed or prior-reference coverage are insufficient'
                if reason and 'stale' in reason.lower():
                    status = 'stale'
            components.append(dict(id=identifier, label=label, weight=weight, value=value, raw_value=raw,
                unit=unit, status=status, reason=reason, data_day=at, measurement_dates=measurement_dates,
                lag_days=(stamp-pd.Timestamp(at)).days if stamp is not None and at else None,
                description=description, contribution=weight*value/expected_weight if value is not None else None,
                availability_basis=self.basis))
        applicable = [c for c in components if c['status'] != 'not_applicable']
        result = combine_factors(components, expected_weight)
        ready = result is not None
        available_weight = math.fsum(c['weight'] for c in applicable if c['status'] == 'ok')
        reason = None if ready else 'Every applicable factor is required; unavailable factors are not zero-filled or reweighted'
        status = 'ok' if ready else 'unavailable'
        if stamp is not None and (self.dataset.finalized_through is None or day > self.dataset.finalized_through):
            status, result, reason = 'unavailable', None, 'Crypto day lacks advancing-boundary/computed six-block finality proof'
        if stamp is not None and (stamp.date() >= cut.date() or (stamp+pd.Timedelta(days=1)).to_pydatetime().replace(tzinfo=timezone.utc) > cut):
            status, result, reason = 'unavailable', None, 'Crypto data day is not closed at the evaluation cut'
        if result is not None and stamp.date() < cut.date()-timedelta(days=2):
            status, reason = 'stale', 'Retained crypto data day is older than the two-day tolerance'
        provenance = [{'id': k, 'provider': s.provider, 'version': s.version, 'unit': s.unit, 'metadata': s.metadata} for k,s in sorted(self.dataset.series.items())]
        events = {h:t for h,t in self.dataset.halvings.items() if day is not None and pd.Timestamp(t).date().isoformat() <= day}
        method_hash = digest({'manifest': MANIFEST, 'sources': provenance, 'actual_halvings': events})
        used = {}
        if stamp is not None:
            for key, source in self.dataset.series.items():
                end = selected_days.get(key) if key in ('ofr','etf_flow_btc') else day
                if end is None:
                    used[key] = None
                    continue
                if key == 'price':
                    begin = ORIGIN
                elif key == 'realized_cap':
                    begin = stamp-pd.Timedelta(days=1854)
                elif key == 'realized_loss_cumulative':
                    begin = stamp-pd.Timedelta(days=1496)
                elif key in ('subsidy_cumulative','fees_cumulative'):
                    begin = stamp-pd.Timedelta(days=1550)
                elif key == 'difficulty':
                    begin = stamp-pd.Timedelta(days=1549)
                elif key == 'etf_flow_btc':
                    pos = bisect_right(self.session_days,end)
                    begin = self.sessions[max(0,pos-136)]
                elif key == 'ofr':
                    pos = bisect_left(self.session_days,end)
                    begin = self.sessions[max(0,pos-629)]
                else:
                    begin = stamp-pd.Timedelta(days=1460)
                start = max(begin, ORIGIN).strftime('%Y-%m-%d') if key != 'ofr' else begin.strftime('%Y-%m-%d')
                rows, dates = self.value_records[key], self.value_dates[key]
                used[key] = {'values': rows[bisect_left(dates,start):bisect_right(dates,end)],
                             'issues': {d:r for d,r in source.issues.items() if start <= d <= end}}
        expiry = None
        if day is not None:
            expiry = (stamp+pd.Timedelta(days=3)).to_pydatetime().replace(tzinfo=timezone.utc)
            for key, selected in selected_days.items():
                if selected is not None:
                    boundary = bisect_right(self.session_days, selected)+2
                    if boundary < len(self.session_days) and self.session_days[boundary] <= day:
                        expiry = min(expiry, self._modeled(key, self.session_days[boundary]))
        for item in provenance:
            selected = selected_days.get(item['id']) if item['id'] in ('ofr', 'etf_flow_btc') else day
            item['data_day'] = selected
            item['first_seen_at'] = self.dataset.series[item['id']].first_seen.get(selected)
        semantic = dict(method=method_hash, day=day, basis=self.basis, status=status, score=result,
                        components=components, used=used)
        return dict(source_id=SOURCE_ID, algorithm=ALGORITHM, method_hash=method_hash,
                    semantic_digest=digest(semantic), data_day=day,
                    evaluated_at=cut.isoformat().replace('+00:00','Z'), availability_basis=self.basis,
                    fresh_until=expiry.isoformat().replace('+00:00','Z') if expiry else None,
                    profile='full-16' if full else 'pre-ETF-14', status=status, reason=reason, score=result,
                    expected_weight=expected_weight, available_weight=available_weight,
                    components=components, provenance=provenance)


def score_dataset(dataset: HtfDataset, *, data_day=None, cut=None, basis='first_seen'):
    cut = instant(cut)
    if data_day is None:
        common = None
        for key in CRYPTO:
            dates = set(dataset.series[key].values) if key in dataset.series else set()
            common = dates if common is None else common & dates
        candidates = [d for d in (common or ()) if d < cut.date().isoformat() and dataset.finalized_through is not None and d <= dataset.finalized_through]
        data_day = max(candidates) if candidates else None
    end = data_day or (cut.date()-timedelta(days=1)).isoformat()
    engine = EvidenceEngine(dataset, basis=basis, cut=cut, end_day=end)
    return engine.score(data_day, cut)


def score_history(dataset: HtfDataset, start_day, end_day, *, basis='modeled_lag'):
    if basis != 'modeled_lag':
        raise ValueError('As-received replay requires selecting archived generations at their actual cuts, not current revised history')
    start, end = pd.Timestamp(start_day), pd.Timestamp(end_day)
    if start < ORIGIN or end < start or (end-start).days >= 10000:
        raise ValueError('History requires an explicit bounded interval starting on/after the price origin')
    engine = EvidenceEngine(dataset, basis=basis, cut=(end+pd.Timedelta(days=1,hours=12,minutes=30)).tz_localize('UTC'), end_day=end_day)
    return [engine.score(d.strftime('%Y-%m-%d'), (d+pd.Timedelta(days=1,hours=12,minutes=30)).tz_localize('UTC')) for d in pd.date_range(start,end,freq='D')]
