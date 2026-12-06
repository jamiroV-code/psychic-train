"""Immutable, opt-in Perp models and closed-calendar-day suggestions.

Production has no default models. Calculations receive only the required trailing
calendar window; failures raise RegistryError rather than becoming a signal.
"""
from __future__ import annotations

import datetime as dt
import importlib
import math
import os
from dataclasses import dataclass, replace
from pathlib import Path
import re
from typing import Callable

import pandas as pd

from api.analytics.perp import series


class RegistryError(ValueError):
    """Invalid model configuration or a failed model calculation."""


@dataclass(frozen=True)
class SeriesRef:
    symbol: str
    venue: str
    series_id: str


MODEL_INPUT_ALLOWLIST = frozenset(
    SeriesRef('BTC', venue, sid) for venue, sid in series.SERIES_REGISTRY
)


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    version: str
    inputs: tuple[SeriesRef, ...]
    signal_range: tuple[str, ...]
    min_history_days: int
    staleness_limit_days: int
    calculate: Callable[[pd.DataFrame], str]
    module: str = ''


@dataclass(frozen=True)
class Suggestion:
    reading: str | None
    data_day: dt.date | None
    reason: str | None


_IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*\Z')
_MODULE = re.compile(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\Z', re.ASCII)
_BANNED = re.compile(
    r'confidence|probability|short|leverage|\d\s*%|[$€£¥]\s*\d|'
    r'\b(?:probabilities|edge|\d+x|target|stop(?:-loss)?)\b|'
    r'\b(?:price|target|level)\s*[:=]?\s*\d|\d[\d,.]*\s*(?:USD|USDT|dollars?)\b',
    re.IGNORECASE,
)


def validate_model(model: ModelSpec) -> None:
    if not isinstance(model, ModelSpec):
        raise RegistryError('MODELS entries must be ModelSpec instances')
    if not isinstance(model.id, str) or _IDENTIFIER.fullmatch(model.id) is None:
        raise RegistryError('model id must be a path-independent identifier')
    for field in ('name', 'version'):
        value = getattr(model, field)
        if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
            raise RegistryError(f'model {field} must be nonempty text')
    if not isinstance(model.module, str):
        raise RegistryError('model module must be text')
    if not isinstance(model.inputs, tuple) or not model.inputs:
        raise RegistryError('inputs must be a nonempty tuple')
    seen = set()
    for ref in model.inputs:
        if (not isinstance(ref, SeriesRef)
                or not all(isinstance(value, str) for value in (ref.symbol, ref.venue, ref.series_id))
                or ref not in MODEL_INPUT_ALLOWLIST or ref in seen):
            raise RegistryError('inputs must be distinct allow-listed BTC series')
        seen.add(ref)
    labels = model.signal_range
    if (not isinstance(labels, tuple) or len(labels) < 2
            or any(not isinstance(label, str) or not label.strip()
                   or any(ord(c) < 32 for c in label) or _BANNED.search(label)
                   for label in labels)):
        raise RegistryError('signal range must contain at least two non-claim labels')
    if len(set(labels)) != len(labels):
        raise RegistryError('signal labels must be distinct')
    for field, minimum in (('min_history_days', 1), ('staleness_limit_days', 0)):
        value = getattr(model, field)
        if type(value) is not int or value < minimum:
            raise RegistryError(f'{field} must be an integer >= {minimum}')
    if not callable(model.calculate):
        raise RegistryError('calculate must be callable')


def load_models() -> tuple[ModelSpec, ...]:
    """Read call-time module configuration, deduplicating genuine import aliases."""
    configured = os.environ.get('SCREENER_PERP_MODEL_MODULES', '').strip()
    if not configured:
        return ()
    result = []
    seen_modules = set()
    seen_ids = set()
    for name in configured.split(','):
        name = name.strip()
        if _MODULE.fullmatch(name) is None:
            raise RegistryError('invalid model module name')
        try:
            module = importlib.import_module(name)
        except Exception as exc:
            raise RegistryError(f'cannot load model module {name}') from exc
        source = getattr(module, '__file__', None)
        key = ('file', os.path.normcase(str(Path(source).resolve()))) if source else ('object', id(module))
        if key in seen_modules:
            continue
        seen_modules.add(key)
        models = getattr(module, 'MODELS', None)
        if not isinstance(models, tuple):
            raise RegistryError(f'{name}.MODELS must be a tuple')
        for model in models:
            validate_model(model)
            if model.id in seen_ids:
                raise RegistryError(f'duplicate model id: {model.id}')
            seen_ids.add(model.id)
            result.append(replace(model, module=name))
    return tuple(result)


def _closed_end(end_day: dt.date | None) -> dt.date:
    closed = series.utc_now().astimezone(dt.timezone.utc).date() - dt.timedelta(days=1)
    if end_day is None:
        return closed
    if type(end_day) is not dt.date or end_day > closed:
        raise RegistryError('end_day must be a closed UTC date')
    return end_day


def _finite(value: object) -> bool:
    if isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except (TypeError, ValueError, OverflowError):
        return False


def _frame(model: ModelSpec, end: dt.date) -> pd.DataFrame:
    refs = [(ref.venue, ref.series_id) for ref in model.inputs]
    return series.closed_daily_frame('BTC', refs, end)


def _suggest_at(model: ModelSpec, frame: pd.DataFrame, end: dt.date) -> Suggestion:
    # The reader preserves qualified columns; do not collapse equal series ids
    # from different venues or carry any input across calendar days.
    refs = [(ref.venue, ref.series_id) for ref in model.inputs]
    if any(ref not in frame.columns for ref in refs):
        return Suggestion(None, None, 'missing-input')
    cutoff = pd.Timestamp(end, tz='UTC')
    data = frame.loc[frame.index <= cutoff, refs]
    finite = data.apply(lambda column: column.map(_finite))
    if data.empty or not finite.any(axis=0).all():
        return Suggestion(None, None, 'missing-input')
    aligned = finite.all(axis=1)
    if not aligned.any():
        return Suggestion(None, None, 'missing-input')
    stamp = data.index[aligned][-1]
    day = stamp.date()
    if (end - day).days > model.staleness_limit_days:
        return Suggestion(None, day, 'stale-input')
    try:
        start = day - dt.timedelta(days=model.min_history_days - 1)
    except OverflowError:
        return Suggestion(None, day, 'insufficient-history')
    if any(finite.index[finite[column]][0].date() > start for column in finite.columns):
        return Suggestion(None, day, 'insufficient-history')
    window = pd.date_range(start, day, freq='D', tz='UTC')
    trailing = data.reindex(window)
    if not trailing.apply(lambda column: column.map(_finite)).all(axis=None):
        return Suggestion(None, day, 'missing-input')
    try:
        reading = model.calculate(trailing.copy())
    except Exception as exc:
        raise RegistryError(f'model calculation failed: {model.id}') from exc
    if not isinstance(reading, str) or reading not in model.signal_range:
        return Suggestion(None, day, 'output-outside-range')
    return Suggestion(reading, day, None)


def suggest(model: ModelSpec, end_day: dt.date | None = None) -> Suggestion:
    validate_model(model)
    end = _closed_end(end_day)
    return _suggest_at(model, _frame(model, end), end)


def replay_suggestions(model: ModelSpec, start_day: dt.date, end_day: dt.date) -> tuple[Suggestion, ...]:
    """Inclusive daily replay with one store read and cutoff-local staleness."""
    validate_model(model)
    end = _closed_end(end_day)
    if type(start_day) is not dt.date or start_day > end:
        raise RegistryError('start_day must be a date no later than end_day')
    frame = _frame(model, end)
    return tuple(_suggest_at(model, frame, start_day + dt.timedelta(days=offset))
                 for offset in range((end - start_day).days + 1))
