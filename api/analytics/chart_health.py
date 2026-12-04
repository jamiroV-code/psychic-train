"""Quality is independent of provider identity and forming-candle status."""
from api.models.screener import ChartHealth


def chart_health(usable, *, stale=False, fetched_at=None, errors=(), gaps=False, known_clock=True):
    if not usable:
        return ChartHealth(state="unavailable", reasons=list(errors) or ["no-usable-prices"])
    reasons = list(errors)
    if stale:
        reasons.append("stale-data")
    if fetched_at is None or not known_clock:
        reasons.append("quality-unknown")
    if gaps:
        reasons.append("incomplete-history")
    return ChartHealth(state="warning" if reasons else "current", reasons=list(dict.fromkeys(reasons)))

