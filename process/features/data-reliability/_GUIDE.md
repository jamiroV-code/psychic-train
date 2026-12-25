# data-reliability

## Scope

Step R of the big upgrade (decision D-48): the data reliability layer that keeps every feed correct and available
without the owner. Layers: L0 deterministic healing (existing supervisor), L1 Write-Audit-Publish audit and failover,
L1.5 deterministic self-repair, L2 LLM diagnosis (R4a) and sandboxed Draft PRs (R4b, owner merges), L3 escalation.

## Key Source Files

- `api/data/freshness_supervisor.py`, `api/data/circuit_breaker.py`, `api/data/supervisor_store.py` (L0, state)
- `api/data/staging_quarantine.py` (today's pre-write validation and quarantine log)
- `api/data/reliability/` (new in R1: `audit.py`, `classes.py`, `checks.py`)
- Spec: `process/research/specs/step-R-data-reliability-layer-spec.md` (r3.3; canonical copy on the `claude/quant-*` spec branches)

## Phases

R1 audit and invariants, R2 second sources, R3 status and SLOs, R4a diagnostician plus L1.5, R4b sandbox Draft PR,
R5 guards and drills. One task folder per phase under `active/`.
