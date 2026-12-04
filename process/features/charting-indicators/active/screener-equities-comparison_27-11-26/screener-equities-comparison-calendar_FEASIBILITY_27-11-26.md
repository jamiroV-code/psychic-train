---
slug: screener-equities-comparison-calendar
date: 2026-11-27
verdict: VIABLE
originating-phase: innovate
---

# XNYS finite schedule runtime feasibility

### Hypothesis

exchange-calendars 4.13.3 can provide timezone-aware XNYS open/close schedules for explicitly requested 2024–2028 display dates, including DST transitions, weekends, holidays, early closes and the Carter closure, on the project's actually installed Python/pandas/numpy/tzdata runtime.

### Mechanism Under Test

`exchange_calendars.get_calendar("XNYS", start="2024-01-01", end="2028-12-31")`, its materialized `.schedule`, `is_session`, timezone conversions and bounded date-query failures. Only XNYS was instantiated; no other exchange was queried.

The probe used the actual `api/.venv/Scripts/python.exe`: Python **3.12.14**, pandas **3.0.6**, numpy **2.5.3**, tzdata **2026.4**. These are installed versions, not merely the project's declared minimum requirements. Core libraries were imported directly from that existing environment, read-only; the calendar and missing auxiliary libraries came from isolated temporary copies of already cached packages.

### Probe Family

**1 — Local process / Node script**, using a standalone local Python script for pure-library runtime behavior.

### Probe Cost Class

**cheap-local — safety gate met.** No application execution, repository tests, builds, formatters, service/container, credentials, user data or market-data requests. Python socket/DNS operations and process spawning were guarded before data-library imports and calendar construction. DNS and socket-creation guard self-tests were blocked before reaching the OS networking operation. This was a Python audit-hook boundary, not a claim of an OS firewall or sandbox against arbitrary native-code networking.

### Probe Method

All shell commands below ran from `C:/Users/jamir/documents/my_site`. File creation/patching used the provided file tools, not repository scripts. No dependency installer was run.

Discovery commands:

```bash
which python python3 py
api/.venv/Scripts/python.exe -I -B -c 'import sys,sysconfig,importlib.metadata as m,json,tempfile,os; names=["pandas","numpy","tzdata","exchange-calendars","pyluach","toolz","korean-lunar-calendar","python-dateutil","six","pytz","pip"]; v={n:next((d.version for d in m.distributions() if d.metadata["Name"].lower().replace("_","-")==n),None) for n in names}; print(json.dumps({"python":sys.version,"executable":sys.executable,"base_prefix":sys.base_prefix,"purelib":sysconfig.get_paths()["purelib"],"versions":v,"temp_root":tempfile.gettempdir(),"pip_cache":os.path.join(os.environ.get("LOCALAPPDATA",""),"pip","Cache")},indent=2))'
which uv
uv --no-config cache dir
api/.venv/Scripts/python.exe -I -B -c 'import tempfile; print(tempfile.mkdtemp(prefix="xnys-feasibility-"))'
```

Actual temporary directory: `C:/Users/jamir/AppData/Local/Temp/xnys-feasibility-h5twl43o`. The first cache search used `wheels-v5` and found no matching directories. Inspecting the reported uv cache root revealed `wheels-v6`; its four package pointer files identified the existing archive directories below. This was a discovery correction, not a package/solver failure.

The original `probe.py` performed this one-time setup before adding `deps` to `sys.path` (setup was not repeated):

```python
import pathlib
import shutil
ROOT = pathlib.Path(__file__).resolve().parent
DEPS = ROOT / "deps"
CACHE = pathlib.Path("C:/Users/jamir/AppData/Local/uv/cache/archive-v0")
ARCHIVES = {
    "exchange-calendars": "EEunlM3k_RzKqocB",
    "pyluach": "H0JClB7QlMnRq6Rp",
    "toolz": "pwGTV9J42LjeAQ3j",
    "korean-lunar-calendar": "bNdqzs8h82vIqIMy",
}
assert not DEPS.exists(), "Run only once in a fresh isolated directory"
for package, archive in ARCHIVES.items():
    shutil.copytree(CACHE / archive, DEPS, dirs_exist_ok=True)
    print(f"CACHE_COPY {package} {archive}")
```

The exact execution command was used twice, first with the overly broad guard accounting described under Failures and Attribution, then with the corrected runtime script below, reusing those same isolated copies:

```bash
api/.venv/Scripts/python.exe -I -B C:/Users/jamir/AppData/Local/Temp/xnys-feasibility-h5twl43o/probe.py
```

Corrected `probe.py` (the successful run; `-I` ignores ambient Python path/user-site configuration and `-B` prevents bytecode writes):

```python
import sys
import pathlib
import json
import importlib.metadata as metadata
import socket

ROOT = pathlib.Path(__file__).resolve().parent
DEPS = ROOT / "deps"
assert DEPS.is_dir(), "Use the already copied isolated dependencies"
print("CACHE_REUSE existing isolated dependency copies; no acquisition")
sys.path.insert(0, str(DEPS))

# Block Python networking/DNS and process escape before importing calendar/data libraries.
blocked = []
local_hostname_reads = []
def network_guard(event, args):
    # Reading the local computer name is not a socket connection or DNS lookup.
    if event == "socket.gethostname":
        local_hostname_reads.append(event)
        return
    if event.startswith("socket.") or event in {"subprocess.Popen", "os.system", "os.posix_spawn"}:
        blocked.append(event)
        raise PermissionError("offline feasibility guard: " + event)
sys.addaudithook(network_guard)
for label, action in [
    ("DNS", lambda: socket.getaddrinfo("offline-probe.invalid", 443)),
    ("SOCKET", socket.socket),
]:
    try:
        action()
    except PermissionError as exc:
        print(f"GUARD_SELF_TEST {label} BLOCKED {exc}")
    else:
        raise AssertionError("network guard self-test failed")
self_test_events = len(blocked)

import pandas as pd
import numpy as np
import tzdata
import exchange_calendars as xcals

expected = {
    "pandas": "3.0.6", "numpy": "2.5.3", "tzdata": "2026.4",
    "exchange-calendars": "4.13.3", "pyluach": "2.3.0",
    "toolz": "1.2.0", "korean-lunar-calendar": "0.4.0",
    "python-dateutil": "2.9.0.post0", "six": "1.17.0",
}
actual = {name: metadata.version(name) for name in expected}
assert actual == expected, (actual, expected)
assert sys.version_info[:3] == (3, 12, 14), sys.version
print("PYTHON", sys.version)
print("EXECUTABLE", sys.executable)
print("VERSIONS", json.dumps(actual, sort_keys=True))
for name, module in [("pandas", pd), ("numpy", np), ("tzdata", tzdata), ("exchange_calendars", xcals)]:
    print("IMPORT_ORIGIN", name, module.__file__)
    if name != "exchange_calendars":
        assert "my_site\\api\\.venv\\Lib\\site-packages" in module.__file__, module.__file__
    else:
        assert pathlib.Path(module.__file__).is_relative_to(DEPS)
print("REQUIRES_DIST", json.dumps(metadata.requires("exchange-calendars")))

start, end = "2024-01-01", "2028-12-31"
cal = xcals.get_calendar("XNYS", start=start, end=end)
schedule = cal.schedule
print("COVERAGE_REQUEST", start, end)
print("COVERAGE_OBSERVED", len(schedule), cal.first_session.isoformat(), cal.last_session.isoformat())
print("COLUMNS", json.dumps(list(schedule.columns)))
print("DTYPES", json.dumps({name: str(dtype) for name, dtype in schedule.dtypes.items()}))
print("CALENDAR_TZ", str(cal.tz), "SESSION_INDEX_TZ", str(schedule.index.tz))
assert list(schedule.columns) == ["open", "break_start", "break_end", "close"]
assert str(schedule["open"].dt.tz) == "UTC"
assert str(schedule["close"].dt.tz) == "UTC"
assert schedule["break_start"].isna().all() and schedule["break_end"].isna().all()
assert schedule.index.min() >= pd.Timestamp(start) and schedule.index.max() <= pd.Timestamp(end)
assert cal.first_session == pd.Timestamp("2024-01-02")
assert cal.last_session == pd.Timestamp("2028-12-29")
assert (schedule["close"] > schedule["open"]).all()
assert not schedule[["open", "close"]].isna().any().any()
print("SCHEDULE_INVARIANTS PASS no missing open/close; close > open; XNYS breaks all NaT")

cases = [
    ("2026-03-06", "14:30", "21:00", "16:00"),
    ("2026-03-09", "13:30", "20:00", "16:00"),
    ("2026-10-30", "13:30", "20:00", "16:00"),
    ("2026-11-02", "14:30", "21:00", "16:00"),
    ("2026-11-27", "14:30", "18:00", "13:00"),
    ("2026-12-24", "14:30", "18:00", "13:00"),
    ("2025-01-10", "14:30", "21:00", "16:00"),
]
for date, open_utc, close_utc, close_et in cases:
    assert cal.is_session(date)
    row = schedule.loc[date]
    opened, closed = row["open"], row["close"]
    assert opened == pd.Timestamp(f"{date} {open_utc}", tz="UTC")
    assert closed == pd.Timestamp(f"{date} {close_utc}", tz="UTC")
    local_open, local_close = opened.tz_convert("America/New_York"), closed.tz_convert("America/New_York")
    assert local_open.strftime("%H:%M") == "09:30"
    assert local_close.strftime("%H:%M") == close_et
    print("SESSION", date, "UTC", opened.isoformat(), closed.isoformat(), "ET", local_open.isoformat(), local_close.isoformat(), "PASS")
for date in ["2026-11-26", "2026-11-28", "2026-11-29", "2025-01-09"]:
    assert not cal.is_session(date)
    assert pd.Timestamp(date) not in schedule.index
    print("NO_SESSION", date, "PASS")

# Explicit weekday dates outside the requested materialization must not become regular sessions.
from exchange_calendars.errors import DateOutOfBounds
for date in ["2023-12-29", "2029-01-02"]:
    try:
        cal.is_session(date)
    except DateOutOfBounds as exc:
        print("OUT_OF_COVERAGE", date, type(exc).__name__, str(exc).replace("\n", " "), "PASS")
    else:
        raise AssertionError("out-of-coverage silently classified: " + date)
    try:
        schedule.loc[date]
    except KeyError:
        print("SCHEDULE_LOOKUP", date, "KeyError PASS")
    else:
        raise AssertionError("out-of-coverage schedule row exists: " + date)
assert len(blocked) == self_test_events, blocked[self_test_events:]
print("RUNTIME_NETWORK_ATTEMPTS", len(blocked) - self_test_events)
print("LOCAL_HOSTNAME_READS", len(local_hostname_reads))
print("RESULT VIABLE: all finite XNYS schedule assertions passed on actual project runtime")
```

### Package Acquisition Boundary

**No package download or installation occurred.** The required calendar and three missing pure-library auxiliaries were already present in the existing uv cache. `shutil.copytree` copied them into the newly created temporary directory; cache contents were only read, not installed into the project/global Python or changed. pandas/numpy/tzdata/python-dateutil/six were reused from the existing project environment. Installed metadata requirements were printed and the observed versions meet all six stated minimums. No solver or fresh-install reproducibility claim is made.

One online metadata read occurred separately before execution: [PyPI 4.13.3 JSON](https://pypi.org/pypi/exchange-calendars/4.13.3/json), used to inspect `requires_dist`; this was not a runtime/offline result or market-data request. Neither that metadata nor upstream documentation was treated as proof of the local schedule results. Cached payloads were not independently re-downloaded or cryptographically re-attested.

### Evidence Captured

Discovery found calendar/pyluach/toolz/korean-lunar-calendar absent from the project environment; pandas/numpy/tzdata and the interpreter matched the versions below. `pip` and `pytz` were also absent. uv cache root was `C:\Users\jamir\AppData\Local\uv\cache`.

First execution cache-copy output:

```text
CACHE_COPY exchange-calendars EEunlM3k_RzKqocB
CACHE_COPY pyluach H0JClB7QlMnRq6Rp
CACHE_COPY toolz pwGTV9J42LjeAQ3j
CACHE_COPY korean-lunar-calendar bNdqzs8h82vIqIMy
```

Successful corrected execution, actual compact output (exit code 0):

```text
CACHE_REUSE existing isolated dependency copies; no acquisition
GUARD_SELF_TEST DNS BLOCKED offline feasibility guard: socket.getaddrinfo
GUARD_SELF_TEST SOCKET BLOCKED offline feasibility guard: socket.__new__
PYTHON 3.12.14 (main, Sep 29 2026, 15:00:58) [MSC v.1944 64 bit (AMD64)]
EXECUTABLE C:\Users\jamir\documents\my_site\api\.venv\Scripts\python.exe
VERSIONS {"exchange-calendars": "4.13.3", "korean-lunar-calendar": "0.4.0", "numpy": "2.5.3", "pandas": "3.0.6", "pyluach": "2.3.0", "python-dateutil": "2.9.0.post0", "six": "1.17.0", "toolz": "1.2.0", "tzdata": "2026.4"}
IMPORT_ORIGIN pandas C:\Users\jamir\documents\my_site\api\.venv\Lib\site-packages\pandas\__init__.py
IMPORT_ORIGIN numpy C:\Users\jamir\documents\my_site\api\.venv\Lib\site-packages\numpy\__init__.py
IMPORT_ORIGIN tzdata C:\Users\jamir\documents\my_site\api\.venv\Lib\site-packages\tzdata\__init__.py
IMPORT_ORIGIN exchange_calendars C:\Users\jamir\AppData\Local\Temp\xnys-feasibility-h5twl43o\deps\exchange_calendars\__init__.py
REQUIRES_DIST ["numpy>=1.26.4", "pandas>=1.5.0", "pyluach>=2.3.0", "toolz>=1.0.0", "tzdata>=2025.2", "korean_lunar_calendar>=0.3.1"]
COVERAGE_REQUEST 2024-01-01 2028-12-31
COVERAGE_OBSERVED 1255 2024-01-02T00:00:00 2028-12-29T00:00:00
COLUMNS ["open", "break_start", "break_end", "close"]
DTYPES {"open": "datetime64[ns, UTC]", "break_start": "datetime64[ns, UTC]", "break_end": "datetime64[ns, UTC]", "close": "datetime64[ns, UTC]"}
CALENDAR_TZ America/New_York SESSION_INDEX_TZ None
SCHEDULE_INVARIANTS PASS no missing open/close; close > open; XNYS breaks all NaT
SESSION 2026-03-06 UTC 2026-03-06T14:30:00+00:00 2026-03-06T21:00:00+00:00 ET 2026-03-06T09:30:00-05:00 2026-03-06T16:00:00-05:00 PASS
SESSION 2026-03-09 UTC 2026-03-09T13:30:00+00:00 2026-03-09T20:00:00+00:00 ET 2026-03-09T09:30:00-04:00 2026-03-09T16:00:00-04:00 PASS
SESSION 2026-10-30 UTC 2026-10-30T13:30:00+00:00 2026-10-30T20:00:00+00:00 ET 2026-10-30T09:30:00-04:00 2026-10-30T16:00:00-04:00 PASS
SESSION 2026-11-02 UTC 2026-11-02T14:30:00+00:00 2026-11-02T21:00:00+00:00 ET 2026-11-02T09:30:00-05:00 2026-11-02T16:00:00-05:00 PASS
SESSION 2026-11-27 UTC 2026-11-27T14:30:00+00:00 2026-11-27T18:00:00+00:00 ET 2026-11-27T09:30:00-05:00 2026-11-27T13:00:00-05:00 PASS
SESSION 2026-12-24 UTC 2026-12-24T14:30:00+00:00 2026-12-24T18:00:00+00:00 ET 2026-12-24T09:30:00-05:00 2026-12-24T13:00:00-05:00 PASS
SESSION 2025-01-10 UTC 2025-01-10T14:30:00+00:00 2025-01-10T21:00:00+00:00 ET 2025-01-10T09:30:00-05:00 2025-01-10T16:00:00-05:00 PASS
NO_SESSION 2026-11-26 PASS
NO_SESSION 2026-11-28 PASS
NO_SESSION 2026-11-29 PASS
NO_SESSION 2025-01-09 PASS
OUT_OF_COVERAGE 2023-12-29 DateOutOfBounds Parameter `date` receieved as '2023-12-29 00:00:00' although cannot be earlier than the first session of calendar 'XNYS' ('2024-01-02 00:00:00'). PASS
SCHEDULE_LOOKUP 2023-12-29 KeyError PASS
OUT_OF_COVERAGE 2029-01-02 DateOutOfBounds Parameter `date` receieved as '2029-01-02 00:00:00' although cannot be later than the last session of calendar 'XNYS' ('2028-12-29 00:00:00'). PASS
SCHEDULE_LOOKUP 2029-01-02 KeyError PASS
RUNTIME_NETWORK_ATTEMPTS 0
LOCAL_HOSTNAME_READS 1
RESULT VIABLE: all finite XNYS schedule assertions passed on actual project runtime
```

### Failures and Attribution

The first execution **exited 1**, after all schedule/date/bounds assertions had passed, because the instrumentation counted every `socket.*` event as a network attempt:

```text
    assert len(blocked) == self_test_events, blocked[self_test_events:]
AssertionError: ['socket.gethostname']
```

This was not discarded as a calendar success. A separate import-only attribution script identified the exact source before correction. Command:

```bash
api/.venv/Scripts/python.exe -I -B C:/Users/jamir/AppData/Local/Temp/xnys-feasibility-h5twl43o/guard_trace.py
```

Exact `guard_trace.py`:

```python
import sys
import socket
import traceback
sys.path.insert(0, "C:/Users/jamir/AppData/Local/Temp/xnys-feasibility-h5twl43o/deps")
def guard(event, args):
    if event.startswith("socket."):
        print("ATTRIBUTION", event, flush=True)
        traceback.print_stack(limit=12)
        raise PermissionError("offline guard: " + event)
sys.addaudithook(guard)
import pandas
import numpy
import tzdata
import exchange_calendars
print("IMPORT_DIAGNOSTIC_COMPLETE")
```

Actual diagnostic output, trimmed to relevant frames (exit 0):

```text
ATTRIBUTION socket.gethostname
  File "C:\Users\jamir\documents\my_site\api\.venv\Lib\site-packages\pandas\compat\_constants.py", line 20, in <module>
    WASM = (sys.platform == "emscripten") or (platform.machine() in ["wasm32", "wasm64"])
  File "C:\Users\jamir\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\Lib\platform.py", line 1024, in machine
    return uname().machine
  File "C:\Users\jamir\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\Lib\platform.py", line 913, in uname
    node = _node()
  File "C:\Users\jamir\AppData\Roaming\uv\python\cpython-3.12-windows-x86_64-none\Lib\platform.py", line 631, in _node
    return socket.gethostname()
IMPORT_DIAGNOSTIC_COMPLETE
```

`gethostname` reads the local machine name; it does not resolve a host or create/connect a socket. The corrected guard permits and separately counts only this local operation, retaining the socket/DNS and process-spawn blocks. It records one local hostname read, zero runtime network/DNS attempts, and both explicit blocking self-tests. No hostname value was printed. The subsequent schedule run exited 0. No package acquisition, solver or calendar computation failure occurred.

### Verdict

**VIABLE**, narrowly for exchange-calendars **4.13.3** with the exact observed project runtime and auxiliary versions. The finite 2024-01-01–2028-12-31 request produced **1,255 sessions**, UTC-aware schedule columns, the required spring/autumn US DST shifts, 18:00Z early closes on 2026-11-27 and 2026-12-24, no Thanksgiving/weekend/Carter sessions, a normal 2025-01-10 session, and explicit out-of-coverage failures. This is a successful isolated runtime feasibility result, not implemented application functionality or an exhaustive exchange-rule audit.

### Resulting Design Constraint

- **What this licenses:** selecting this pinned library/runtime combination for an XNYS regular-session schedule design with explicitly bounded history/current-date coverage. Use the returned UTC instants and `America/New_York` conversions rather than fixed UTC offsets or weekday-only session rules. Retain the observed distinction between timezone-naive session-date labels and timezone-aware open/close instants.
- **What this forbids:** treating missing or out-of-range data as an ordinary 09:30–16:00 session; assuming 16:00 ET on early-close dates; treating every weekday as tradable; assuming session labels themselves carry UTC timezone information; extrapolating unmaterialized dates silently. The tested calendar rejects dates outside its first/last sessions with `DateOutOfBounds`; direct schedule lookup raises `KeyError`. Requested civil-date endpoints and first/last actual sessions are not identical, so coverage metadata must remain explicit. This probe does not authorize dependency/config changes or implementation.
- **What remains uncertain (known-gap):** future unscheduled exceptional closures, intraday halts, correctness of every historical rule, extended/pre/post-market sessions and auctions, other exchanges, deployment-platform parity, dependency resolution from a fresh lock/install, broader application integration, performance/load behavior and upgrade behavior. Rules are maintained library data, not a live exchange notice feed; a 2028 schedule is not a promise that future exceptional closures are already known. No dynamic refresh/update policy was tested. **Real data provider availability, authorization, symbol coverage, rate limits, price freshness and live data semantics are UNTESTED.** No Hyperliquid, LSE, ECB or other market-data provider call occurred.

### Scope and Cleanup

Only this assigned repository evidence artifact was written. No application source, dependency declaration, lockfile, configuration, `.github/`, project/global environment, existing cache, watchlist, layout, service or user data was modified by this probe. Existing cache directories were read and copied into the probe's own temporary directory; execution used `-B` to avoid bytecode writes into the project environment. No repo test/build/lint/formatter command was run.

Both temporary scripts and all temporary dependency copies were removed together, using this exact command after evidence capture:

```bash
api/.venv/Scripts/python.exe -I -B -c 'import pathlib,shutil; p=pathlib.Path("C:/Users/jamir/AppData/Local/Temp/xnys-feasibility-h5twl43o"); assert p.parent==pathlib.Path("C:/Users/jamir/AppData/Local/Temp") and p.name=="xnys-feasibility-h5twl43o"; shutil.rmtree(p); print("TEMP_REMOVED",str(p),not p.exists())'
```

Actual output:

```text
TEMP_REMOVED C:\Users\jamir\AppData\Local\Temp\xnys-feasibility-h5twl43o True
```
