"""Step R data reliability layer (D-48).

Phase R1: Write-Audit-Publish. Every write of provider data passes `audit.audit_batch` first; the verdicts are
counted per run in `supervisor.sqlite3` (`audit_results`, `dataset_subsources`). Pure functions, except the run
scope in `audit.py`.
"""
