"""v4 shadow readiness report (FR-8, AC-8, D3-5, V-17). Store and config only; no network."""
from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from api.analytics.attention import discovery, narratives
from api.analytics.attention.universe import load_universe_rows
from api.analytics.chart_health import chart_health_for_status
from api.data.attention import perp_symbols, registry, scoring_settings
from api.models.discovery import (
    DiscoveryReadinessResponse,
    ReadinessCoinTypeRow,
    ReadinessCoverageCell,
    ReadinessCoverageRow,
    ReadinessSourceColumn,
)

V4_CONFIG_PATH = discovery.V4_CONFIG_PATH

COIN_TYPE_ORDER: tuple[tuple[str, str], ...] = (
    ("defi_l1_l2_with_trends", "DeFi / L1 / L2 with Trends"),
    ("other_with_trends", "Other coins with Trends"),
    ("without_trends", "Coins without Trends"),
)

DEFI_L1_L2_NARRATIVES = frozenset({"defi", "l1", "l2", "layer1", "layer2", "layer-1", "layer-2"})


def classify_coin_type(
    symbol: str,
    *,
    has_trends: bool,
    has_defillama: bool,
    narrative_ids: set[str] | None = None,
) -> str:
    """Assign a coin to one of the three V-17 readiness cohorts."""
    if not has_trends:
        return "without_trends"
    nids = {n.lower() for n in (narrative_ids or ())}
    if has_defillama or (nids & DEFI_L1_L2_NARRATIVES):
        return "defi_l1_l2_with_trends"
    return "other_with_trends"


def compute_readiness(
    cfg: dict,
    coin_states: Mapping[str, Mapping[str, str]],
    *,
    coin_types: Mapping[str, str] | None = None,
    as_of: str = "",
    window: int = 30,
) -> DiscoveryReadinessResponse:
    """Pure readiness calculation over v4 config and per-coin source states (`"ok"` counts toward coverable weight)."""
    weights = {src: float(w) for src, w in (cfg.get("source_weights") or {}).items() if w > 0}
    floor = float(cfg.get("min_covered_weight", 30.0))
    wver = int(cfg.get("weights_version", 4))

    buckets: dict[str, list[float]] = {k: [] for k, _ in COIN_TYPE_ORDER}
    all_coverable: list[float] = []

    for sym, states in coin_states.items():
        cov = sum(w for src, w in weights.items() if states.get(src) == "ok")
        all_coverable.append(cov)
        ctype = (coin_types or {}).get(sym)
        if ctype not in buckets:
            ctype = classify_coin_type(
                sym,
                has_trends=(states.get("trends") == "ok"),
                has_defillama=(states.get("defillama") == "ok"),
            )
        buckets[ctype].append(cov)

    rows: list[ReadinessCoinTypeRow] = []
    for ctype, label in COIN_TYPE_ORDER:
        vals = buckets[ctype]
        n = len(vals)
        reaching = sum(1 for v in vals if v >= floor)
        rows.append(
            ReadinessCoinTypeRow(
                coin_type=ctype,  # type: ignore[arg-type]
                label=label,
                coin_count=n,
                max_coverable_weight=round(max(vals), 4) if vals else 0.0,
                median_coverable_weight=round(float(median(vals)), 4) if vals else None,
                min_coverable_weight=round(min(vals), 4) if vals else None,
                coins_reaching_floor=reaching,
                share_reaching_floor=round(reaching / n, 6) if n else None,
            )
        )

    total = len(all_coverable)
    total_reaching = sum(1 for v in all_coverable if v >= floor)
    status = "ok" if total > 0 else "no-data"
    reason = "" if total > 0 else "no-eligible-coins"
    return DiscoveryReadinessResponse(
        as_of=as_of,
        window=window,  # type: ignore[arg-type]
        weights_version=wver,
        min_covered_weight=floor,
        status=status,
        reason=reason,
        total_coins=total,
        coins_reaching_floor=total_reaching,
        share_reaching_floor=round(total_reaching / total, 6) if total else None,
        by_coin_type=rows,
        chart_health=chart_health_for_status(
            status,
            source="attention_discovery_readiness",
            as_of=as_of or None,
            reason=reason or None,
            dataset_id="attention_discovery",
        ),
    )


def build_readiness(
    today: date,
    *,
    window: int = 30,
    config_path: Path | None = None,
    universe_path: Path | None = None,
    probe_path: Path | None = None,
) -> DiscoveryReadinessResponse:
    """Build the v4 shadow readiness report from stored series only (no network)."""
    cfg = discovery.load_config(config_path or V4_CONFIG_PATH)
    end = today - timedelta(days=1)
    as_of = end.isoformat()
    urows, reason = load_universe_rows(universe_path)
    if not urows:
        return DiscoveryReadinessResponse(
            as_of=as_of,
            window=window,  # type: ignore[arg-type]
            weights_version=int(cfg.get("weights_version", 4)),
            min_covered_weight=float(cfg.get("min_covered_weight", 30.0)),
            status="no-data",
            reason=reason or "no-universe-snapshot",
            by_coin_type=[
                ReadinessCoinTypeRow(
                    coin_type=k,  # type: ignore[arg-type]
                    label=lbl,
                    coin_count=0,
                    max_coverable_weight=0.0,
                    coins_reaching_floor=0,
                )
                for k, lbl in COIN_TYPE_ORDER
            ],
            chart_health=chart_health_for_status(
                "no-data",
                source="attention_discovery_readiness",
                as_of=as_of,
                reason=reason or "no-universe-snapshot",
                dataset_id="attention_discovery",
            ),
        )

    u = discovery.eligibility(cfg, urows, today=today)
    eligible = u.eligible
    doc = narratives.load_narratives()
    nm = narratives.memberships(eligible, discovery.min_narrative_coins(cfg), doc, auto=True)
    sym_narratives: dict[str, set[str]] = {}
    for nid, syms in nm.visible.items():
        for s in syms:
            sym_narratives.setdefault(s, set()).add(nid)

    day_settings = discovery.settings_for_day(cfg, end)
    impls = discovery.source_impls(cfg)
    weighted = [src for src, w in cfg["source_weights"].items() if w > 0]

    coin_states: dict[str, dict[str, str]] = {}
    coin_types: dict[str, str] = {}
    cells: dict[str, list[ReadinessCoverageCell]] = {}
    for sym in eligible:
        states: dict[str, str] = {}
        row: list[ReadinessCoverageCell] = []
        for src in weighted:
            s_cfg = day_settings[src]
            if s_cfg.end_date is not None and end > s_cfg.end_date:
                states[src] = "ended"
                row.append(ReadinessCoverageCell(source=src, state="ended"))
                continue
            min_days = scoring_settings.gate_points(s_cfg.history_gate, window)
            if src == discovery.SLOT:
                stores = (*discovery.EXCHANGE_SERIES.values(), discovery.FALLBACK_SERIES)
            else:
                stores = impls[src]
            cell = _coverage_cell(src, sym, stores, today, probe_path, min_days)
            states[src] = "ok" if cell.state == "ok" else "unavailable"
            row.append(cell)
        coin_states[sym] = states
        cells[sym] = row
        coin_types[sym] = classify_coin_type(
            sym,
            has_trends=(states.get("trends") == "ok"),
            has_defillama=(states.get("defillama") == "ok"),
            narrative_ids=sym_narratives.get(sym),
        )

    resp = compute_readiness(cfg, coin_states, coin_types=coin_types, as_of=as_of, window=window)
    weights = {src: float(cfg["source_weights"][src]) for src in weighted}
    resp.coverage_sources = [ReadinessSourceColumn(source=src, weight=weights[src]) for src in weighted]
    resp.coverage = sorted(
        (ReadinessCoverageRow(symbol=sym, covered_weight=round(sum(weights[c.source] for c in row
                                                                    if c.state == "ok"), 4), cells=row)
         for sym, row in cells.items()),
        key=lambda r: (r.covered_weight, r.symbol),
    )
    return resp


def _coverage_cell(src: str, sym: str, stores, today: date, probe_path: Path | None,
                   min_days: int) -> ReadinessCoverageCell:
    """Best state over a source's stores: ok, else filling (most days), else waiting or no-market."""
    best: ReadinessCoverageCell | None = None
    for st_name in stores:
        sr = registry.read_series(st_name, sym, today, probe_path, min_days=min_days)
        if sr.state == "ok":
            return ReadinessCoverageCell(source=src, state="ok", days=len(sr.points))
        if sr.points and (best is None or len(sr.points) > best.days):
            cf = sr.counts_from.isoformat() if sr.counts_from else None
            best = ReadinessCoverageCell(source=src, state="filling", days=len(sr.points), counts_from=cf)
    if best is not None:
        return best
    if src == "perp_oi" and perp_symbols.not_applicable(sym, today) is True:
        return ReadinessCoverageCell(source=src, state="no-market")
    return ReadinessCoverageCell(source=src, state="waiting")
