"""Only explicitly approved, owner-confirmed model readings cross this boundary."""
from __future__ import annotations

from api.analytics.perp import pending, registry
from api.data.perp import confirmation_log


def build_handover() -> dict:
    models = registry.load_models()
    history = confirmation_log.read()
    if history.status == "unreadable":
        return {"status": "history unreadable", "entries": []}
    entries = []
    for model in models:
        confirmation = pending.last_confirmation(model.id, history)
        if confirmation is None or not pending.approval_state(model, history)["approved"]:
            continue
        entries.append({
            "reading": confirmation["reading"], "data_day": confirmation["data_day"],
            "confirmed_at_utc": confirmation["ts_utc"], "model_id": model.id,
            "model_name": confirmation["model_name"],
            "model_version": confirmation["model_version"],
        })
    return {"status": "confirmed" if entries else "no confirmed perp reading", "entries": entries}
