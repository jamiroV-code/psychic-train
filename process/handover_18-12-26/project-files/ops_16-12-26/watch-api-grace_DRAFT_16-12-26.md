# Draft task: stop watch-api restarting mysite-api while it is still starting (16-12-26, not briefed yet)

Problem: since PR 309 mysite-api takes about 3 min to listen (16:43:25 start, ~16:46:30 listening). deploy/watch-api.ps1 runs every 2 min; on one failed probe it logs "DOWN: api" and runs Stop-ScheduledTask, Stop-ApiPortListener, Start-ScheduledTask (lines ~116-128). The first uvicorn keeps starting and binds; the second exits code 3 (WinError 10048). The API then serves from an orphan PID, the task shows "Ready", the next restart kills the "orphan listener", and a false Telegram DOWN alert fires. Same pattern in api.log at 09:23 and 15:47.

Wanted: (1) a startup grace period (no probe/restart while a mysite-api-started python process younger than N min, default 5 from config, is alive but not listening), or 2 consecutive failed probes before a restart; guard test. (2) Separately: find why startup grew to ~3 min after PR 309 and move work out of the import/startup path if possible.
Scope: deploy/watch-api.ps1 (+ config key) and a guard test; sync-main.ps1 / start-api.ps1 only if needed.
Done when: a slow deliberate restart gives no second start, no DOWN alert, no exit-code-3 line, task "Running".
