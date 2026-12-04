"""Replay model-local owner decisions without ever accepting a suggestion."""
from __future__ import annotations

import datetime as dt

from api.analytics.perp import registry, series
from api.data.perp import confirmation_log
from api.data.perp.confirmation_log import LogState
from api.models.perp import PerpModelsResponse


def last_confirmation(model_id: str, history: LogState) -> dict | None:
    if history.status == "unreadable":
        return None
    return next((record for record in reversed(history.records)
                 if record["model_id"] == model_id and record["event"] == "confirm"), None)


def approval_state(model: registry.ModelSpec, history: LogState) -> dict:
    latest = None if history.status == "unreadable" else next(
        (record for record in reversed(history.records)
         if record["model_id"] == model.id and record["event"] in {"approve", "withdraw"}), None,
    )
    approved = latest is not None and latest["event"] == "approve"
    version = latest["model_version"] if approved else None
    return {"approved": approved, "approved_version": version,
            "approved_older_version": approved and version != model.version}


def _quiet_rejection(model: registry.ModelSpec, history: LogState,
                     suggestion: registry.Suggestion) -> dict | None:
    if history.status == "unreadable" or suggestion.reading is None:
        return None
    rejection = next((record for record in reversed(history.records)
                      if record["model_id"] == model.id and record["event"] == "reject"), None)
    if rejection is None or rejection["model_version"] != model.version:
        return None
    if rejection["reading"] != suggestion.reading:
        return None
    first = dt.date.fromisoformat(rejection["data_day"])
    last = series.utc_now().date() - dt.timedelta(days=1)
    if first > last:
        return None
    replay = registry.replay_suggestions(model, first, last)
    if any(item.reading != rejection["reading"] or item.reason is not None for item in replay):
        return None
    return {"reading": rejection["reading"], "data_day": rejection["data_day"],
            "rejected_at_utc": rejection["ts_utc"]}


def model_state(model: registry.ModelSpec, history: LogState,
                suggestion: registry.Suggestion | None = None) -> dict:
    """State precedence: invalid output, insufficient, confirmed, quiet, pending."""
    current = registry.suggest(model) if suggestion is None else suggestion
    confirmation = last_confirmation(model.id, history)
    confirmed = None if confirmation is None else {
        "reading": confirmation["reading"], "data_day": confirmation["data_day"],
        "confirmed_at_utc": confirmation["ts_utc"],
        "model_version": confirmation["model_version"],
        "older_version": confirmation["model_version"] != model.version,
    }
    quiet = None
    if current.reason == "output-outside-range":
        state = "error"
    elif current.reading is None:
        state = "insufficient"
    elif confirmed is not None and current.reading == confirmed["reading"]:
        state = "confirmed"
    else:
        quiet = _quiet_rejection(model, history, current)
        state = "rejected-quiet" if quiet is not None else "pending"
    return {**approval_state(model, history), "last_confirmed": confirmed,
            "quiet_rejection": quiet, "state": state}


class UnknownModel(LookupError):
    pass


class DecisionMismatch(ValueError):
    pass


def model_by_id(model_id: str) -> registry.ModelSpec:
    model = next((item for item in registry.load_models() if item.id == model_id), None)
    if model is None:
        raise UnknownModel(model_id)
    return model


def build_models_response() -> PerpModelsResponse:
    models = registry.load_models()
    history = confirmation_log.read()
    metadata: dict[dt.date, dict] = {}
    payload = []
    for model in models:
        current = registry.suggest(model)
        points = {}
        if current.data_day is not None:
            if current.data_day not in metadata:
                day = current.data_day.isoformat()
                response = series.build_series_response("BTC", day, day)
                metadata[current.data_day] = {
                    (item.venue, item.id): item.points[0] for item in response.series
                }
            points = metadata[current.data_day]
        inputs = []
        for ref in model.inputs:
            point = points.get((ref.venue, ref.series_id))
            inputs.append({
                "series_id": ref.series_id, "venue": ref.venue,
                "value": point.value if point is not None else None,
                "as_of_utc": point.as_of_utc if point is not None else None,
                "date": current.data_day.isoformat() if current.data_day is not None else None,
            })
        payload.append({
            "id": model.id, "name": model.name, "version": model.version, "module": model.module,
            "signal_range": list(model.signal_range), "inputs": inputs,
            "suggestion": {"reading": current.reading,
                           "data_day": current.data_day.isoformat() if current.data_day else None,
                           "reason": current.reason},
            **model_state(model, history, current),
        })
    return PerpModelsResponse(history_status=history.status, torn_tail=history.torn_tail, models=payload)


def apply_decision(model_id: str, event: str, payload: dict[str, str]) -> confirmation_log.AppendResult:
    """Resolve identity first, then verify fresh data while holding the one history lock."""
    model = model_by_id(model_id)
    record = {"event": event, "model_id": model.id, "model_name": model.name,
              "model_version": payload["model_version"]}
    if event in {"confirm", "reject"}:
        record.update(reading=payload["reading"], data_day=payload["data_day"])

    def check_current(_history: LogState) -> None:
        current_model = model_by_id(model_id)
        if payload["model_version"] != current_model.version or model.name != current_model.name:
            raise DecisionMismatch("model changed")
        if event in {"confirm", "reject"}:
            current = registry.suggest(current_model)
            if (current.reading is None or current.reason is not None
                    or current.reading != payload["reading"]
                    or current.data_day is None
                    or current.data_day.isoformat() != payload["data_day"]):
                raise DecisionMismatch("suggestion changed")

    return confirmation_log.append(record, check_current=check_current)
