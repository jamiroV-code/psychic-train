---
name: spec:pair-trading-timetable-v2-slice-1a
description: "Slice 1a of Pair Trading Timetable v2 (server read model), PLAN-ready. Reviews the owner's Slice 1a research against the frozen spec (rev 2.1) and main at ce42f49; adopts its partitioned, lock-free, bitemporal read model with a short/long interval index, superseded-time revision resolution, async snapshot routes and pure ASGI Server-Timing; corrects twelve points (criteria mapping, publish lag, end-of-day rule, DPAPI-encrypted supply archive, Linux move, dependencies); lists the change requests the frozen spec needs. Revision 2 applies the owner audit: in-memory detail store, point-in-time unlock size from a supply history, per-request row and flag projection, orjson encoder with a CPU cap, folder discovery, origin-echo Timing-Allow-Origin, Hypothesis."
date: 12-12-26
metadata:
  type: spec
  feature: pair-trading
  parent: pair-trading-timetable-v2_SPEC_10-12-26.md (FROZEN rev 2.1)
  status: VALIDATED-DRAFT revision 2.5 (13-12-26, PR #291 review; 2.4 from PVL iteration 001); Step Zero run and filed; PLAN passed PVL, EXECUTE on the owner's word
---

# Timetable v2, Slice 1a: server read model (SPEC)

- **Date:** 12-12-26 (Europe/Brussels).
- **Status:** VALIDATED-DRAFT revision 2.4. The owner's audit (12-12-26 07:10), validation (11:43), decisions of 13:22 and the PVL on the owner's Step Zero run are applied; every change request and question is decided (section 10). Child of the frozen spec [`pair-trading-timetable-v2_SPEC_10-12-26.md`](pair-trading-timetable-v2_SPEC_10-12-26.md) (rev 2.1, frozen 10-12-26 22:05). It changes nothing in the frozen spec by itself; section 9 lists the change requests (CR-1a-1 to CR-1a-12).
- **Inputs:** the owner's research "Pair Trading Timetable v2 Slice 1a: Server Read Model, Lock-Free IndexSnapshot, Bitemporal Architecture and Engineering Blueprint" (12-12-26, 1,201 lines; called "the research" below); the frozen spec; `jamiroV-code/psychic-train` `main` at `ce42f49` (12-12-26, PR #286, Phase 09 merged; re-checked at `545e24d`, PR #288, which changes one test only); the ops spec `ops-linux-laptop-server-spec.md` r2.1 (production moves to a Debian 13 laptop).
- **Companion:** the section-wide UI spec [`../pair-trading-ui-upgrade_12-12-26/pair-trading-ui-upgrade_SPEC_12-12-26.md`](../pair-trading-ui-upgrade_12-12-26/pair-trading-ui-upgrade_SPEC_12-12-26.md) reuses this slice's read-model pattern, Server-Timing middleware and wire rules (its section 9).
- **Scope:** frozen Slice 1a only: TT-1 to TT-6 and TT-67, the Step Zero profile (frozen 10.1) and the FZ-4 supply-archive audit (frozen R.0).

### Revision history

| Rev | When | What |
|---|---|---|
| 2.5 | 13-12-26, review of PR #291 | The writer checks on its own every interval as well as on a reader's poke, so staleness after an idle spell is bounded by time and not by the next request (4.4 step 2); the interval is 2 s by the PV-5 rule |
| 2.4 | 12-12-26, PVL on the Step Zero run | The owner-data profile puts the cold cost in per-coin Phase 06 loaders (1,833 archive-day reads, 21 DuckDB connections and the embedded conditions in one v1 call), so a build reads each partition file once and calls no loader (4.2, T1a-22); live sizes come from the in-memory supply archive (4.6.1); `observed_at` and `fetched_at` are not a write time, so `known_at` stays the end of the archive day (5.2 item 2); cold-build growth is a stated risk (8) |
| 2.3 | 12-12-26 13:22, owner decisions | CR-1a-12 approved: size at `asof` mirrors Phase 06 `load_supply` exactly, `unavailable-input` "no archived supply snapshot" before the archive's first day and `missing` "the source did not return this coin on <day>" after it but before the coin's first day; `SupplyArchive` holds the shared day list (4.6.1, 5.2 item 5, T1a-15). The v1 branch of the shared `/timeline` route runs through `anyio.to_thread.run_sync`, encoding included, so it never blocks the event loop before Slice 1b removes it (4.10, T1a-1, 7). `ingest_anomalies` leaves the `Server-Timing` `desc`, which carries only `g<gen>` (4.3, 4.11, T1a-12) |
| 2.2 | 12-12-26, Step Zero build | Step Zero tool built (path follows the repo's flat `api/scripts/pair_trading_*` names; 4.1, 5.4). Building the audit found that 5.2 item 5 and T1a-15 assume "no archived supply snapshot" before every coin's first day, while Phase 06 `load_supply` returns `missing` "the source did not return this coin on <day>" for a coin first archived after the archive began: proposed CR-1a-12 in the PLAN, not applied here |
| 2.1 | 12-12-26 11:43, owner validation | VALIDATED-DRAFT. `seg_part` widened to `uint16` (daily partitions pass 255 within about 9 months); T1a-21 reworded to "no runtime package"; `orjson==3.11.9` resolution checked on Windows and Linux (4.9) |
| 2 | 12-12-26 07:10, owner audit | Two critical gaps closed: the snapshot now holds the event-detail store (4.8.2), so `/timeline/events` needs no disk; unlock size is computed at `asof` from an in-memory supply history (4.6.1), never baked at build time. Query-dependent `row` and flag bits move out of the snapshot into a per-request projection (4.8.1). `orjson` declared now as the encoder (4.9) with a 10 ms CPU cap per request (4.10). The refresh check discovers new files by `scandir` and debounces only hot-only changes (4.4). `Timing-Allow-Origin` echoes a matching origin only (4.11). Hypothesis added as a dev dependency (6). Decisions locked (10); CR-1a-9 to CR-1a-11 added |
| 1 | 12-12-26 06:33 | First draft from the Slice 1a research |

---

## 0. Summary

1. **The research is strong and mostly adopted.** Fifteen of its design choices go into this spec (section 1); two of them, the pre-encoded detail store and the `orjson` encoder, came back in revision 2 after the owner's audit. The most valuable is a flaw it found in the frozen design. A single `max_span_ms` lower bound (frozen 10.2) collapses to index 0 as soon as one open-ended or multi-year span exists, such as an emission band or a running incident. A 30-day short/long split with a prefix-max array fixes it, bit-exact against brute force (CR-1a-1).
2. **Twelve points are corrected** (section 2). Four matter most:
   - The research maps its tests to the wrong acceptance-criteria IDs.
   - It redefines `publish_lag_s` against `effective_at`; the frozen definition uses `announced_at`.
   - Its end-of-day rule (23:59:59.999Z) can expose an archive day up to an hour early on 1h bars. The frozen D+1 00:00 rule stays.
   - Its FZ-4 audit reads CoinGecko supply files as plain JSON, but they are DPAPI-encrypted per Windows user.
3. **Repo facts that shape the build** (section 3):
   - FastAPI is locked at 0.141.1. `orjson` 3.11.9 is already installed (through `ccxt`); this slice declares it directly and uses it as the encoder (owner decision, 4.9). Measured here: 20,000 stubs encode in 1.4 ms with `orjson` against 6.6 ms with Pydantic plus `.tolist()`.
   - The API runs one uvicorn worker, so one snapshot per process.
   - Today's timeline routes are sync `def`.
   - Production is moving to Debian 13 (Linux 6.12, coarse ext4 timestamps), so the fingerprint needs `st_ino`.
4. **The design** (section 4):
   - An immutable `IndexSnapshot` of typed NumPy columns built by one background writer. It holds only per-event facts that do not depend on the query; `row` and the leg, tier and span flag bits are projected per request (4.8.1).
   - The snapshot also holds the pre-encoded event details (4.8.2) and each coin's supply history (4.6.1), so `/timeline/events` and "as known on" sizes need no disk.
   - Cold partitions are shared between snapshots; a change that touches only hot partitions is debounced 15 s, anything else reloads at once.
   - The request path does no I/O at all. A background check lists the watched folders and stats their files once a second, stale-while-revalidate.
   - The three snapshot routes are `async def`.
   - One selection core serves `/timeline` and `/timeline/ledger`, so TT-6 holds by construction.
   - Revisions resolve "as known on" with one vectorised `superseded_ms` mask, tombstones included.
   - Server-Timing comes from a pure ASGI middleware; `Timing-Allow-Origin` echoes the request's origin only when it is configured.
5. **Step Zero comes first** (section 5). It runs the profile and the FZ-4 audit on the owner's data copy. Its numbers decide two open choices (payload encoding and debounce) and give the supply history its first date.
6. **Tests** (section 6): the seven frozen criteria with correct IDs, plus 21 slice-internal checks, including a guard that the request path never touches the disk and a golden test that "as known on" sizes never read a later supply snapshot. Property and state-machine tests use Hypothesis.
7. **Decisions** (section 10): all locked by the owner on 12-12-26.

---

## 1. What the research got right (adopted)

| # | Research finding | Adopted as | Section |
|---|---|---|---|
| A-1 | Latency is a chain of five layers (directory scan and file I/O, JSON decode and allocation, pydantic instantiation, response encoding, repeated helper reads); measure each before building | Step Zero protocol, with the decisions it feeds | 5 |
| A-2 | Fingerprint on `(path, size, mtime_ns)`, compare with `!=` only, never use `st_ctime` (NTFS tunnelling, Linux semantics) | Fingerprint rule, plus `st_ino` (A-2b) | 4.2 |
| A-2b | Add `st_ino` when non-zero: every `tempfile → os.replace` gets a new inode, which rules out same-size, same-tick collisions | Adopted; essential on Debian 13 (section 2, C-8) | 4.2 |
| A-3 | Bounded retry on Windows `PermissionError` (10/20/40 ms); keep the last good partition | Adopted, with a stated stale flag | 4.4 |
| A-4 | Cold month partitions shared between snapshots; hot month debounced 15 s; a fingerprint is committed only after its snapshot is built | Adopted | 4.4 |
| A-5 | Typed, C-contiguous 1D columns; never `dtype=object`; categorical values as dictionary codes; ids in a tuple with an id → position map | Adopted | 4.3 |
| A-6 | `max_span_ms` fails on open-ended and multi-year spans; split at 30 days into a short set (prefix-max bound) and a small long set (masked directly) | Adopted (CR-1a-1) | 4.5 |
| A-7 | "As known on" resolution by a global `superseded_ms` column computed at build, with `rev_seq` for ties and tombstones for removals | Adopted (CR-1a-8) | 4.6 |
| A-8 | Deep immutability: frozen slotted dataclass, read-only arrays (views inherit it), and the `MappingProxyType` shallow-proxy trap | Adopted, with three hard rules | 4.3 |
| A-9 | Warm, I/O-free reads as `async def`, avoiding AnyIO's 40-token thread pool; readiness event for the cold start; non-blocking refresh lock; stale-while-revalidate | Adopted (CR-1a-3, CR-1a-4) | 4.4, 4.10 |
| A-10 | Server-Timing in pure ASGI middleware, never `BaseHTTPMiddleware`; `Timing-Allow-Origin`, because web (:3150) and API (:8150) are different origins | Adopted | 4.11 |
| A-11 | One selection function for `/timeline` and `/timeline/ledger`; facets by `np.bincount` before paging; deterministic tie-break on a precomputed id order | Adopted; TT-6 by construction | 4.7 |
| A-12 | `/timeline/events`: order-preserving dedupe, `missing_ids`, 422 above 200 ids, `snapshot_gen` echo | Adopted (CR-1a-5) | 4.8 |
| A-13 | `jsonable_encoder` is banned on the hot path | Adopted, with a guard test | 4.9, 6 |
| A-14 | `details_by_id`: pre-encoded event detail in the snapshot, structurally shared from cold partitions | Adopted in revision 2 (owner audit), as three segments per revision row so `asof` values can be joined in without parsing | 4.8.2 |
| A-15 | `orjson` with `OPT_SERIALIZE_NUMPY` on contiguous columns | Adopted in revision 2 (owner decision Q-1a-2) | 4.9 |

---

## 2. Corrections

| # | The research says | The facts | This spec |
|---|---|---|---|
| C-1 | Its test table maps TT-2 to incremental rebuilds, TT-3 to lock-free reads, TT-4 to a 300 KB payload, TT-5 to `/timeline/events` and TT-67 to bitemporal fields | The frozen spec defines TT-2 as slices equal to brute force, TT-3 as partition reload with byte equality, TT-4 as stubs without detail fields, TT-5 as `effective_at`/`known_at` per table 4.3, and TT-67 as lock-free reads | Tests re-mapped to the frozen IDs (section 6). The research's extra checks are kept as T1a checks |
| C-2 | `publish_lag_s = (known_ms − eff_ms) // 1000` | Frozen 4.3: `publish_lag_s = known_at − announced_at` (the site's delay after the source published). `known_after_event` is the separate `known_at > effective_at` flag | Frozen definition kept. The research's quantity is useful for scheduled events (how much notice the market had), so CR-1a-6 adds it as `notice_s = effective − known` |
| C-3 | Date-only archives become known at 23:59:59.999Z of the day | Frozen 4.3: the end of the archive day = D + 1 day, 00:00 UTC. With 1h bars, the last close at or before 23:59:59.999 is the 23:00 close, which can come up to an hour before a late archive write; D+1 00:00 is the first close after the whole day | Frozen rule kept; the research's benchmark becomes a test of the frozen rule (T1a-9) |
| C-4 | A new `governance_not_retained` code | Governance votes come from the same headline store (`governance.py:137`); frozen 3.6 uses `headlines_not_retained` for L2 and L3 | No new code |
| C-5 | Hypothesis (`@given`, `RuleBasedStateMachine`) with CI profiles | Hypothesis is not in `api/pyproject.toml` or `uv.lock`; the frozen spec lifts "no new dependency" for one dev dependency (`@axe-core/playwright`) only | Owner decision Q-1a-3: Hypothesis joins the `dev` group (dev only, no runtime footprint). Property tests use `@given` with a fixed `derandomize=True` CI profile; the partition tests use `RuleBasedStateMachine` (section 6) |
| C-6 | `orjson.dumps(..., OPT_SERIALIZE_NUMPY)` as the primary encoder | `orjson` 3.11.9 is in `uv.lock` only as a dependency of `ccxt`; it is not declared. FastAPI 0.141.1 serialises declared response models in Rust (0.130+) | Owner decision Q-1a-2: `orjson` is declared in `api/pyproject.toml` now, pinned to the locked 3.11.9 (no new package in the environment), and is the encoder for the three snapshot routes (4.9, CR-1a-7) |
| C-7 | Register the routes in `test_universe_router.py` | That file does not exist. The guards are `PAGE_ROUTER_CONTRACTS` in `test_freshness_coverage_guards.py` (`pair_trading/timeline.py` already registered, line 62) and `api/tests/pair_trading/test_timeline_router.py` | New routes live in `routers/pair_trading/timeline.py`, so they need no new registration; their tests go in `test_timeline_router.py` |
| C-8 | Windows NTFS and Defender throughout | The ops spec r2.1 moves production to a Debian 13 laptop (ext4, `noatime`, systemd). Debian 13 ships Linux 6.12, before multigrain timestamps (6.13), so two same-size writes within one tick can share `(size, mtime_ns)` | Cross-platform design: `os.stat` (not `DirEntry.stat`, which reports `st_ino = 0` on Windows) supplies `st_ino` on both systems; the Windows retry stays for the current host |
| C-9 | The FZ-4 audit reads `coingecko-supply` members as JSON and checks `circulating_supply` values | CoinGecko members are DPAPI-encrypted per Windows user and never stored in clear text (`coingecko_store.py:6-46`) | The audit calls `supply_archive.dates` and `unlock_measures.load_supply` as the owner's Windows user, and reports dates, counts and states only, never a CoinGecko value (5.2) |
| C-10 | Its kit (section 7) profiles by importing a `compose` callable and writes reports | Read-only toward the data folder (it writes only to `--out-dir`), but it executes repo code and walks the whole data folder | Ported at PLAN into `api/scripts/pair_trading/timeline_step_zero.py`, reviewed, run on a data copy with `PAIR_TRADING_COLLECTOR=0`, output folder outside the data root (5.4) |
| C-11 | Benchmarks at 100,800 events over 24 month partitions | The headline store keeps 90 days (by first sight), and 21 of about 74 coins have curated schedules, so real counts are far lower | Step Zero records real counts; budgets are still proven on the frozen 20,000-event fixture |
| C-12 | The UI research (its section 8) proposes the same `async def` pattern for `/screen`, `/screen/co-movement` and `/pair` | Those routes read bars through DuckDB on every call (disk I/O) | Only I/O-free snapshot routes are `async def`; bar-reading routes stay sync `def` (UI spec 9.2) |

---

## 3. Facts checked on `main` (`ce42f49`)

| Fact | Where |
|---|---|
| FastAPI locked 0.141.1 (declared `>=0.115`), Starlette 1.6.0, Pydantic 2.13.5, NumPy 2.5.3, AnyIO 4.15.1, uvicorn 0.53.0 | `api/uv.lock`, `api/pyproject.toml:7-16` |
| `orjson` 3.11.9 present only as a dependency of `ccxt` (with a platform marker); Hypothesis absent; dev group is `pytest` only. Current releases (PyPI, 12-12-26): `orjson` 3.13.0, Hypothesis 6.173.2 | `api/uv.lock:302, 1178`; `api/pyproject.toml:21-24` |
| Python pinned to 3.12 | `api/.python-version` |
| One uvicorn worker in production | `deploy/start-api.ps1:53` |
| App lifespan exists (starts the OHLCV refresh worker); CORS then GZip (`minimum_size=1000`); origins from `SCREENER_CORS_ORIGINS` | `api/main.py:58, 93, 127-133` |
| Timeline routes are sync `def`; `compose` builds the v1 response | `api/routers/pair_trading/timeline.py:67-68`; `api/analytics/pair_trading/timeline.py:173` |
| Router contract guard has `pair_trading/timeline.py` | `api/tests/tooling_guards/test_freshness_coverage_guards.py:45, 62` |
| Headline store prunes items whose `first_seen_at` is older than 90 days | `api/data/pair_trading/headline_store.py:18, 188-194` |
| Governance votes are headline-store items (protocol lane) | `api/analytics/pair_trading/governance.py:137` |
| CoinGecko values are DPAPI-encrypted per user; tests use a fake codec | `api/data/pair_trading/coingecko_store.py:6-46` |
| `load_supply` checks the source approval and the redenomination rule first, then takes the newest archived snapshot on or before `now`; before the first it returns `unavailable-input` "no archived supply snapshot"; an unreadable member gives `source-unavailable`; a snapshot without the coin gives `missing` "the source did not return this coin on <day>", with no fallback to an older day | `api/analytics/pair_trading/unlock_measures.py:145-165` |
| Unlock revisions are dated on the archive day first seen; a change across a gap is dated on the later day | `api/analytics/pair_trading/unlock_revisions.py:1-8` |
| The supply archive is immutable: first write wins (`os.link`), members are read-only, and only the run's own UTC date is ever written, so an earlier day's folder never changes | `api/data/pair_trading/supply_archive.py:1-12` |
| Supply inputs live in `supply/archive/coingecko-supply/<day>/supply_inputs.json`, DPAPI-encoded; unlock size is `pct_circulating(tokens, load_supply(coin, now))` with Decimal arithmetic | `unlock_measures.py:21-28, 76-90, 145-175`; `supply.py:217-236` |
| Timeline unlock events carry `record.size` (that `Sourced` value) and `draw_scale` derived from it | `api/analytics/pair_trading/timeline.py:61-67, 204` |
| Headline files are written by atomic replace (`cache._atomic_write_json`), so a rewrite gets a new inode | `api/data/pair_trading/headline_store.py:8, 41` |

---

## 4. Slice 1a design (normative)

### 4.1 Files

**New:**
- `api/analytics/pair_trading/timeline_index.py`: `PartitionColumns`, `IndexSnapshot`, `IndexManager` (build, refresh, readiness).
- `api/analytics/pair_trading/timeline_select.py`: `TimelineQuery`, `select(snap, q) -> np.ndarray`, `facets`, `order`.
- `api/analytics/pair_trading/timeline_wire.py`: per-request projection (4.8.1), detail assembly (4.8.2) and encoding (4.9).
- `api/analytics/pair_trading/timeline_supply.py`: `SupplyArchive` and `SupplyHistory` ingest through the codec and the vectorised size at `asof` (4.6.1).
- `api/middleware/__init__.py`, `api/middleware/server_timing.py`: pure ASGI middleware and the timing holder.
- `api/scripts/pair_trading_timeline_step_zero.py`: read-only profile and FZ-4 audit tool (5.4), with `api/tests/pair_trading/test_timeline_step_zero.py`. Flat name, as the repo's other 12 `api/scripts/pair_trading_*` scripts.
- Tests: `api/tests/pair_trading/{test_timeline_index.py, test_timeline_select.py, test_timeline_stubs.py, test_timeline_time_semantics.py, test_timeline_supply_asof.py, test_timeline_wire.py, test_server_timing.py}`, with a shared Hypothesis profile in `api/tests/pair_trading/conftest.py`.

**Changed:**
- `api/routers/pair_trading/timeline.py`: v2 `/timeline`, plus `/timeline/events` and `/timeline/ledger`.
- `api/models/pair_trading/timeline.py`: `TimelineResponseV2`, `EventStubs`, `TimelineEventsResponse`, `LedgerPage`.
- `api/main.py`: lifespan prewarm and middleware registration.
- `api/pyproject.toml` and `api/uv.lock`: `orjson==3.11.9` declared in `dependencies` (already locked); `hypothesis==6.173.2` in the `dev` group.
- `api/tests/pair_trading/no_verdict.py`: the new models, seeded requests and header names.
- `api/tests/pair_trading/test_timeline_router.py`.

**Untouched:** collectors, jobs, stores' write paths, `sources.json`, `selection.ts`, every web file (Slice 1b owns the client).

### 4.2 Partitions, sources and fingerprints

| Partition | Files | Produces | Hot |
|---|---|---|---|
| `headlines:YYYY-MM` | `headlines/items-YYYY-MM.json` | Every stored item of every lane, with its family code (exchange, official, news, protocol, service-status) and, for the protocol lane, governance votes through the space map | Current UTC month |
| `headline-runs` | `headlines/runs/*.json` | Coverage spans per lane and source | Yes |
| `gov-spaces` | `governance_spaces.json` | Space → coin map | No |
| `unlocks:<day>` | Curated `supply_archive` days (manifest and entries) | Unlock events, revision rows, tombstones (4.6) | Newest day |
| `supply-inputs:<day>` | `supply/archive/coingecko-supply/<day>/supply_inputs.json`, decoded through the codec | One `SupplyArchive` day and one `SupplyHistory` entry per coin for that day (4.6.1); values in memory only | Newest day |
| `identity`, `universe` | `identity.json`, the universe snapshot | Row keys, symbols, coin dictionary | No |
| (overlay) | `_status/*.json` | `chart_health`, `lane_health`; never in the index. The writer keeps them in a separate immutable `StatusOverlay`, replaced by one reference assignment when a status file's fingerprint changes, without an index rebuild; handlers read `manager.status` from memory | Yes (checked every second, no debounce) |

- Slice 1a indexes items of **all** lanes now, with a family code. The query exposes only the kinds the view ships (exchange lane until Slice 4), so Slice 4 adds families without touching the index.
- **Fingerprint** = `(rel_path, st_size, st_mtime_ns, st_ino)` from `os.stat` (`st_ino` omitted when 0). Compared with `!=` only; `st_ctime` is never used. Directory listings use `os.scandir`, but its `DirEntry.stat()` is not used for fingerprints because it reports `st_ino = 0` on Windows.
- **Watched folders** (the discovery set, 4.4 step 2): `headlines/`, `headlines/runs/`, each unlock source's `supply/archive/<source_id>/`, and `supply/archive/coingecko-supply/`; plus the fixed files `governance_spaces.json`, `identity.json` and the universe snapshot. A partition exists when its file or day folder exists; a new month file or day folder is a new partition, and a removed one drops its partition.
- **Ingest once (PVL PV-1).** A build reads and decodes each partition file once and derives every row with the Phase 06 and 07 pure functions (`pct_circulating` on a `SupplyInput` built from memory, `draw_scale`, the schedule and revision mappers). It never calls a per-coin loader (`supply.unlocks`, `supply.unlock_events`, `unlock_revisions.history`, `unlock_measures.load_supply`, `unlock_measures.load_price`), never reads bars (no DuckDB connection) and never builds the conditions. Where a Phase 06 or 07 function mixes loading and mapping, its pure part is split out and the v1 function keeps calling it, so v1 output is unchanged (T1a-22).
- **Cold days never change.** The supply archive writes only the run's own UTC date and never rewrites a member (Facts), so a day folder older than today is fingerprinted once and then only listed. Only today's folders and the current headline month are stat-ed every second.
- CoinGecko-derived size measures (L4 percentages) are computed through Phase 06 functions with the codec, held in memory only, and never written anywhere (F-3 unchanged).

### 4.3 `IndexSnapshot`

The snapshot holds only facts about an event that no query parameter changes. Everything that depends on `scope`, the legs, the tier, `span_h` or `asof` is computed per request (4.6.1, 4.8.1).

```text
@dataclass(frozen=True, slots=True)
IndexSnapshot
  gen: int                          # increases by 1 per publish; echoed as snapshot_gen
  built_at_ms: int; index_as_of: str
  fingerprints: Mapping[str, tuple]  # partition -> fingerprint used
  partition_state: Mapping[str, str] # ok | stale (last good kept) | unreadable (no good copy), with reason text
  partitions: tuple[PartitionColumns, ...]   # cold ones shared by reference with the previous snapshot

  # event rows: one row per revision of an event, C-contiguous, writeable=False, sorted by (start_ms, id_ord)
  id: tuple[str, ...]; id_ord: int32[n]      # lexicographic order of ids (tie-break)
  id_rows: Mapping[str, tuple[int, ...]]     # id -> its revision rows, in rev_seq order
  start_ms: int64; end_ms: int64              # point events end == start; open end = INT64_MAX
  known_ms: int64; ann_ms: int64              # ann_ms = INT64_MIN when not stated
  kind: uint8; family: uint8; coin: uint16    # coin = coin-dictionary code; market-wide rows use their source's code
  prec: uint8; basis: uint8
  iflags: uint8                               # intrinsic bits only, same values as the wire:
                                              #   revised=1 (rev_seq > 0), known_after_event=4, open_end=16
  tokens: float64                             # unlock amount as stated; NaN for other kinds (the Decimal string stays in the detail store)

  # live size (asof = live): Phase 06 pct_circulating and Phase 07 draw_scale at build, NaN = absent
  live_size_pct: float64; live_scale: float64
  # supply history for "as known on" (4.6.1), values in memory only (F-3)
  supply_archive: SupplyArchive               # the archive's day list, shared by every coin (CR-1a-12)
  supply: Mapping[int, SupplyHistory]         # coin code -> history, aligned to supply_archive

  # interval index (4.5)
  short_pos: int32[ns]; short_start_ms: int64[ns]; short_prefix_max_end: int64[ns]; long_pos: int32[nl]
  # bitemporal (4.6)
  logical_id: uint32; rev_seq: uint16; superseded_ms: int64; tombstone: bool
  # detail store (4.8.2): positions into the partitions' segment tuples, so cold bytes are shared, never copied
  seg_part: uint16[n]; seg_idx: int32[n]   # uint16: daily unlock and supply-input partitions pass 255 within about 9 months
  # coverage
  coverage: Mapping[(family, coin), tuple[Span, ...]]; retention_cutoff_ms: int64   # now − 90 d at build
  dictionaries: Mapping[str, tuple[str, ...]]   # kind, family, coin, prec, basis codes
  ingest_anomalies: int

PartitionColumns (frozen, per partition)
  the same row columns for its own rows, plus
  detail_segs: tuple[tuple[bytes, bytes, bytes], ...]   # per row, 4.8.2
  rev_frag: tuple[bytes, ...]                           # per row: one pre-encoded revisions[] entry
```

Not in the snapshot, by design: `row` (an index into the response's `rows` or `market_wide_rows`, which depend on `scope` and the legs), the flag bits `inside_bar` (depends on the tier), `both_legs` (depends on the legs) and `in_span` (depends on `span_h`), and any size at a finite `asof`. Frozen 10.2 listed `size_pct` and `flags` as index columns; CR-1a-9 and CR-1a-11 record the change.

Hard rules (A-8):
1. Every array has `flags.writeable = False` before publish.
2. Mappings are `MappingProxyType` over dicts whose builder references are deleted, with deeply immutable values (`int`, `str`, `bytes`, `tuple`, frozen dataclasses).
3. The snapshot holds no reference to the manager, a closure or a lock, so there are no cycles and the old snapshot is freed when its last reader returns.

### 4.4 Build and refresh protocol

1. **Cold start.** The existing `lifespan` (`main.py:58`) starts `IndexManager.prewarm()` on a daemon thread and keeps serving. Requests that arrive before snapshot 1 await an `asyncio.Event`, which the writer sets through `loop.call_soon_threadsafe`; all of them share one build (single flight). Budget ≤ 3 s cold (TT-1).
2. **The request path does no I/O.** A handler reads `snap = manager.current` and `status = manager.status` once and uses only those objects. If at least one check interval has passed since the last check, it calls `manager.poke()`, which schedules a check on the writer thread and returns at once. The writer also runs the check every interval on its own when no request comes, so status and partition changes are seen within one interval plus a build even after an idle spell (rev 2.5). **The check** runs `os.scandir` over the watched folders (4.2) to find added and removed partition files and day folders, then calls `os.stat` on today's files, the current headline month, `headlines/runs/*.json` and the fixed files (never `DirEntry.stat()`). On the owner's data that is about 6 listings and 20 to 40 stats; Step Zero records the real count and time.
3. **Refresh** on the writer thread, under `refresh_lock.acquire(blocking=False)`; if a refresh is already running, the poke is dropped. Only changed partitions are re-read. **Debounce rule:** when every change is to a hot partition (current month, runs, today's unlock and supply days), the rebuild waits until 15 s (monotonic clock) have passed since the last hot rebuild. When any change is a new or removed partition, or a change to a cold partition, the rebuild starts at once and takes any pending hot change with it. Unchanged partitions are reused by reference. The global columns are re-concatenated and re-sorted, `superseded_ms` and the interval index are recomputed, and the snapshot is published with one reference assignment. New fingerprints are committed only inside the published snapshot, so a write between check and publish is seen at the next check.
4. **Stale-while-revalidate.** Responses always come from the current snapshot and state `index_as_of` and `snapshot_gen`. Freshness lag is at most 1 s plus build time, plus up to 15 s when only hot files changed. `force_refresh=True` (tests only) builds synchronously.
5. **Errors.** On Windows, `PermissionError` (WinError 5 and 32) gets three retries at 10, 20 and 40 ms. A file that still fails, or JSON that does not parse, keeps the previous partition with `partition_state = stale` and the reason "file unreadable since <time>; showing the version read at <time>". Lane health shows the existing `source-unavailable` state with that reason. With no previous copy, the partition is `unreadable` and its family and coin coverage reads `source-unavailable`. A bad partition never fails the build.
6. **Ingest validation.** A record with `end < start` is stored with `end = start` and counted (`ingest_anomalies` in the snapshot, logged as a count at each swap). A missing `known_at` is never filled from `effective_at`: the event is dropped and counted, because a time the site cannot prove is not invented.

### 4.5 Interval index (CR-1a-1)

An event overlaps the window `[q0, q1]` when `start ≤ q1` and `end ≥ q0`.

- At build, events with `end − start ≤ 30 d` go to the **short** set and the rest to the **long** set. The long set holds open ends (`INT64_MAX`), multi-year emission segments and long incidents.
- **Short:** `hi = searchsorted(short_start_ms, q1, "right")`; `lo = searchsorted(short_prefix_max_end, q0, "left")`, where `short_prefix_max_end = maximum.accumulate(short_end_ms)`, which is non-decreasing and therefore searchable. Every index below `lo` ends before `q0`. A mask on `[lo, hi)` gives the exact set.
- **Long:** a direct vectorised mask over the small long set.
- **Merge:** `np.sort(np.concatenate([short_pos[sel_s], long_pos[sel_l]]))`, positions into the global arrays, already in `(start_ms, id_ord)` order.
- **Proof of exactness:** the short-set bound is exact because the prefix max is monotone; the long set is masked in full. TT-2 checks equality with brute force on 1,000 random windows. The research's measurement: 2,910 rows scanned and 0.061 ms per 7-day window, against 47,928 rows for `max_span_ms`, with five 2-year unlocks in 100,000 events.

### 4.6 Bitemporal fields and "as known on" (CR-1a-8)

- **Per kind,** `effective_at`, `known_at` and `announced_at` follow frozen table 4.3 exactly. Date-only knowledge (curated unlock archive days) is `D + 1 d 00:00 UTC` (C-3).
- **Revision rows.** Each curated archive day that changes an unlock event adds a row with the same `logical_id`, `rev_seq` increasing in archive order, and `known_ms` = the end of that day. An event that leaves the schedule adds a **tombstone** row at the day it was first seen missing. A missing archive day is never a removal: it is the frozen `archive_gap` state, and a change found across a gap is dated on the later day, as in `unlock_revisions.py`.
- **`superseded_ms`.** At build: `lexsort((rev_seq, known_ms, logical_id))`; for row k, `superseded_ms[k] = known_ms[k+1]` when the next row has the same `logical_id`, else `INT64_MAX`.
- **Mask at `asof`:** `(known_ms ≤ asof) & (asof < superseded_ms) & ~tombstone`. One vectorised expression on the slice. Equal `known_ms` within a `logical_id` gives the earlier row an empty interval, so only the highest `rev_seq` matches. Live mode uses `asof = +∞`.
- **Derived values:** `publish_lag_s = (known_ms − ann_ms) // 1000` where `ann_ms` is stated, else null with `instant_not_stated`; `known_after_event = known_ms > start_ms`; `notice_s = (start_ms − known_ms) // 1000` (CR-1a-6). Floor division keeps sub-second signs.

### 4.6.1 Unlock size as known on (frozen 4.5, FZ-4, CR-1a-9, CR-1a-12)

Frozen 4.5 computes unlock size measures with `now = asof`. A size baked at build time would put today's circulating supply into every past view, so the snapshot keeps the inputs and the request computes the value. The rules mirror Phase 06 `load_supply` exactly, in its order (CR-1a-12), so the timetable and the coin drawer never disagree.

```text
SupplyArchive (frozen, slots), one per snapshot, arrays read-only, sorted by day
  day: int32[k]                # archive days holding a `supply_inputs.json` member (a day without it is skipped, as Phase 06)
  day_end_ms: int64[k]         # archive day D -> D+1 00:00 UTC (the frozen end-of-day rule, C-3)
  day_state: uint8[k]          # ok | source-unavailable (member unreadable; Phase 06 stops at that day, no fallback)
  day_reason: tuple[str, ...]  # the codec's reason when unreadable, else ""

SupplyHistory (frozen, slots), one per coin, arrays read-only, aligned to SupplyArchive.day (length k)
  returned: bool[k]            # the day's records include the coin (matched by `coin_id`, as Phase 06's callers do)
  circulating: float64[k]      # NaN when absent or not positive
  observed_ms: int64[k]        # observed_at, else fetched_at, else the day start (Phase 06's basis)
  coin_rule: uint8             # constant rules: source not approved, redenominated without a ratio
```

- **Ingest** (writer thread): each `supply-inputs:<day>` member is decoded once through `coingecko_store.decode_doc` with the codec, reduced to the arrays above, and the decoded document is dropped. Every coin's arrays cover every archive day, so the archive days before a coin's first record hold `returned = false`. Nothing is written anywhere (F-3).
- **Live** (`asof` absent): the stub uses `live_size_pct` and `live_scale`, computed at build from the same arrays with Phase 06's live rule: the newest archive day on or before `now`'s UTC date, and `stale` against `now`. No `load_supply` call per coin (4.2, ingest once); T1a-15 checks equality with `pct_circulating(tokens, load_supply(coin, now))` and Phase 07 `draw_scale`. The newest day only changes with a new day folder, which triggers a rebuild, so these are exact for the snapshot's lifetime.
- **At `asof`**, per unlock row in the slice, vectorised by coin, in Phase 06's order:
  1. `coin_rule` set: `null` with that rule's state and reason (Phase 06 checks these before reading the archive).
  2. `k = searchsorted(day_end_ms, asof, "right") − 1`. `k < 0` (no archive day known yet at `asof`): `null`, `unavailable-input`, "no archived supply snapshot" (Phase 06 `NO_SNAPSHOT`; frozen R.0 FZ-4).
  3. `day_state[k]` is `source-unavailable`: `null`, `source-unavailable`, `day_reason[k]`.
  4. `returned[k]` false, which covers every archive day before the coin's first record: `null`, `missing`, "the source did not return this coin on <day[k]>" (Phase 06 `NOT_RETURNED`; CR-1a-12). Never an older day's figure.
  5. `circulating[k]` NaN: `null`, `unavailable-input`, "circulating supply missing".
  6. Otherwise `size = tokens / circulating[k] × 100` and `scale` from the Phase 07 limits; the detail's `Sourced` state is `stale` when `asof − observed_ms[k]` exceeds the source's `stale_after_seconds`, as Phase 06 does against `now`.
- **Faithfulness:** the float formula is checked against Phase 06's Decimal arithmetic (T1a-15): equal to 1e-12 relative for every (unlock row, supply day) pair of the fixture, with equal states and reasons, including a coin first archived after the archive began and a day with an unreadable member. The reference for the day chosen at `asof` is `load_supply(coin, now = start of asof's UTC day − 1 ms)`, which picks the same day under the D+1 00:00 rule.
- **No look-ahead:** changing or adding any supply day with `day_end_ms > asof` leaves every value at `asof` unchanged (property test, T1a-15).
- **Cost:** one `searchsorted` per coin present in the slice, plus a vector division. The 731-day all-coins slice stays inside the 10 ms CPU cap (4.10).

### 4.7 Selection core, facets, order and paging

- `TimelineQuery` is a frozen dataclass of the validated parameters: range, scope, legs, kinds, `asof`, `news`, `span_h`, facets, sort, dir, page.
- **`select(snap, q)`:** interval slice (4.5), then vectorised masks (kinds, scope and row filter, families, `asof` from 4.6), returning sorted positions. `/timeline` and `/timeline/ledger` call this same function on the same pinned snapshot, so their id sets are equal by construction (TT-6).
- **Facets:** `np.bincount(col[matched], minlength=len(dict))` per facet over the whole match, before paging.
- **Order:**
  - Date ascending is the snapshot order itself (no sort).
  - Date descending is a reversed view, made contiguous before encoding.
  - Coin and kind (frozen TT-73, Slice 5) use `np.lexsort((id_ord[m], key[m]))`.
  - Footprint columns arrive in Slice 6 (frozen TT-48) through the same function.
- **Paging:** 100 per page; `total`, `in_window` and `snapshot_gen` in every page. When `snapshot_gen` changes between pages, the client restarts paging (Slice 1b).
- The internal name `id_ord` deliberately avoids "rank" (no-verdict `FIELD_WORDS`); it is never sent.
- **Other consumers.** `select`, the facet counter and `manager.current` are plain module functions and objects, so other routes can read the same snapshot without I/O. The UI spec's Screen events group (its 7.1, slice PT-UI-2) adds a per-coin count and a "next start after t" helper to `timeline_select.py` later, with its own tests. Slice 1a builds neither and its criteria do not change.

### 4.8 Wire contracts (frozen 7.1 and 7.2, plus CR-1a-5)

- **`/timeline` v2** (`TimelineResponseV2`): as frozen 7.1, with stubs covering the full query range, plus `snapshot_gen`. Columns are the frozen `start_ms`, `end_ms`, `known_ms`, `kind`, `row`, `prec`, `basis`, `scale`, `size_pct` and `flags`; open ends are `null` on the wire, never `INT64_MAX`.
- **Encoding:** absolute epoch milliseconds by default. If Step Zero shows the default-range payload on owner data above 300 KB uncompressed, PLAN switches the time columns to seconds relative to `range.start` (`*_s`). That changes encoding only, not meaning. The research measured about 54 bytes per event absolute and 45 relative; Step Zero records the real maximum event count for the 731-day all-coins query.
- **`/timeline/events?ids=&asof=`:** at most 200 ids (422 above), deduplicated in first-seen order. Response `{snapshot_gen, items: [TimelineEvent...], missing_ids: [...]}`; an id unknown in this snapshot never fails the batch. `asof` follows the same rules as `/timeline` (CR-1a-10): an id whose rows are all known after `asof` is a missing id, and the item shows the revision and size as known at `asof`.
- **`/timeline/ledger`:** as 4.7. Inverted ranges (`start > end`) return 422.

#### 4.8.1 Per-request projection (CR-1a-11)

`timeline_wire.project(snap, positions, q, rows)` builds the frozen stub columns for one response, vectorised over the selected positions:

| Wire column | Computed from |
|---|---|
| `row` | `row_lut[coin[pos]]`, where `row_lut` maps a coin code to its index in this response's `rows` (built from `scope` and the legs) or in `market_wide_rows` |
| `flags` | `iflags[pos]` OR the query bits: `inside_bar` (2) when `prec` is an instant and `start_ms % bar_ms ≠ 0` at the response's tier (frozen 4.2; bars are aligned to UTC multiples); `both_legs` (8) by the frozen rule with this query's legs; `in_span` (32) from this query's `span_h` once spans exist (Slice 6; 0 until then) |
| `size_pct`, `scale` | `live_size_pct`, `live_scale`, or the `asof` computation of 4.6.1 |
| `start_ms`, `end_ms`, `known_ms`, `kind`, `prec`, `basis` | the snapshot columns; open ends become `null` |

A test changes only `scope`, the legs, the tier or `span_h` between two requests on one pinned snapshot and checks that only the dependent columns change (T1a-16).

#### 4.8.2 Event detail store (owner audit, restores the research's `details_by_id`)

`/timeline/events` must answer from memory (T1a-1) and return the full `TimelineEvent` (TT-4). At build, each revision row's `TimelineEvent` JSON is encoded once and cut into three byte segments around the two values that depend on `asof` and before the closing brace:

```text
seg0 + <record.size: Sourced JSON> + seg1 + <draw_scale JSON> + seg2 + ',"revisions":[' + <entries> + ']}'
```

- Segments hold everything else: the record without its size, `date_basis`, `title`, `url`, `detail`, provenance and `notice_s`. They come from the same Pydantic models as v1, encoded with `orjson`, so field order and escaping match the contract.
- `<entries>` are the `rev_frag` bytes of the id's rows with `known_ms ≤ asof` (all rows when live), in `rev_seq` order. The visible row is the one that passes the 4.6 mask; its segments are used.
- `<record.size>` and `<draw_scale>` are encoded per request from 4.6.1 (at most 200 small objects).
- The request joins bytes; it never parses JSON, builds a Pydantic model or reads a file. A contract test decodes every item with `TimelineEvent.model_validate_json` and compares live items with v1 `compose()` output field by field (TT-4).
- Segments live in each `PartitionColumns`, so a cold partition's bytes are shared by reference across snapshots; the snapshot keeps only `seg_part` and `seg_idx`.



### 4.9 Serialization (owner decision Q-1a-2)

- **Encoder:** `orjson.dumps(payload, option=OPT_SERIALIZE_NUMPY | OPT_NON_STR_KEYS, default=_refuse)`, returned in a `Response(media_type="application/json")`. The route still declares `response_model=` so the OpenAPI schema stays complete; FastAPI does not re-validate a returned `Response`.
- **Columns go in as NumPy slices**, contiguous after fancy indexing. Float columns carry NaN for absent values; `orjson` writes NaN and Infinity as `null` (checked here with 3.11.9), so the output stays RFC 8259 JSON. Nullable integer columns (`end_ms`, open ends only) go through `.tolist()` with the open-end positions set to `None`; that is one column, and the long set is small.
- **`OPT_NON_STR_KEYS`** writes `kind_codes: dict[int, …]` keys as strings, as Pydantic does.
- **`_refuse`** raises `TypeError` for any type `orjson` does not know, so an object array or a stray model fails loudly in tests.
- **Measured** in this container (20,000 stubs, 11 columns, 2.1 MB): `orjson` 1.4 ms p50, 1.5 ms p95; Pydantic `TypeAdapter.dump_json` with `.tolist()` 6.6 ms p50, 7.4 ms p95. Both produced the same bytes length. Step Zero repeats it on owner data.
- **Equivalence test** (T1a-17): for every fixture response, `json.loads(orjson_bytes) == json.loads(TypeAdapter(Model).dump_json(model))`, so the contract does not drift from the models.
- **Banned on these routes:** `jsonable_encoder` and `ORJSONResponse` (deprecated in FastAPI 0.131). A guard test greps the three timeline modules.
- **Dependency:** `orjson==3.11.9` in `api/pyproject.toml` `dependencies`, the version already locked through `ccxt`, so `uv.lock` gains a direct edge and no new runtime package. **Checked 12-12-26** on a scratch relock of `main`: `uv lock` added only `hypothesis` 6.173.2 and `sortedcontainers` 2.4.0 (dev); the `api` package now depends on `orjson` with no marker (before, it came only through `ccxt` behind `python_full_version < '3.15' and implementation_name == 'cpython' and platform_machine in '… x86_64 AMD64 …'`); the locked 3.11.9 has cp312 wheels for `win_amd64`, `win_arm64`, `manylinux_2_17_x86_64`, `manylinux_2_17_aarch64` and `musllinux_1_2_x86_64`; and `uv pip compile --python-platform` resolves `orjson==3.11.9` for both `x86_64-pc-windows-msvc` and `x86_64-unknown-linux-gnu`. Moving to 3.13.0 is a separate change.

### 4.10 Route style (CR-1a-4)

- `/timeline`, `/timeline/events` and `/timeline/ledger` become `async def` (owner decision Q-1a-1). They do no I/O (4.4 step 2); their CPU work is a slice, masks, facets, projection and encoding. A test asserts the handlers never call `open`, `os.stat` or `os.scandir`, by patching those to raise during the call (T1a-1).
- **CPU cap:** each handler's synchronous work is at most 10 ms p95 on the 20,000-event fixture for the 731-day all-coins query (`time.thread_time_ns` around the handler body, T1a-18). Over the cap, the work moves to `anyio.to_thread.run_sync` for that route; it never stays on the loop.
- **v1 on the same route, until Slice 1b (owner fix 12-12-26 13:22):** `/timeline` is one `async def` route. `?v=2` takes the snapshot path above; the default v1 branch runs as one function through `await anyio.to_thread.run_sync(...)`: universe load, leg, range and kind checks, `compose()` (store reads and DuckDB), and the encoding, `TypeAdapter(TimelineResponse)` validate then `dump_json(by_alias=True)`, returned as a `Response`. That is the same worker pool and 40-token limiter FastAPI uses for today's sync route, and the same bytes FastAPI 0.141 emits for it. The encoding goes in the thread too because, for an `async def` route, FastAPI validates and serializes a returned model on the event loop. `HTTPException` and `AnchorError` keep their status codes and details. T1a-1 checks it; Slice 1b removes the branch.
- `/evidence` and every bar-reading route stay sync `def`.
- **Why:** under 50 concurrent requests, sync handlers queue for the 40 AnyIO tokens and contend for the GIL. The research measured p99 108 ms with threads, against a 19.5 ms wave on the loop.

### 4.11 Server-Timing middleware

- **Where:** `api/middleware/server_timing.py`, pure ASGI, added in `main.py` after GZip, so it wraps the app as the outer layer.
- **How:**
  - On each `http` scope it puts a fresh mutable holder into a `ContextVar` before calling the app.
  - Handlers record phases into that holder. A mutable holder is needed because a sync handler runs in a copied context, where a plain `ContextVar.set` would not reach back.
  - On `http.response.start` it appends the headers through `MutableHeaders(scope=message)`.
- **Header:** `Server-Timing: snap;dur=…;desc="g<gen>", slice;dur=…, facets;dur=…, ser;dur=…, tot;dur=…`, exactly these five names in this order; `desc` carries only the snapshot generation. Metric names avoid every no-verdict word (checked by the gate, T1a-12). The frozen 10.2 names `compute` and `serialize` are replaced (CR-1a-7).
- **`Timing-Allow-Origin`:** echoes the request's `Origin` only when it exactly matches an entry of `SCREENER_CORS_ORIGINS`, with `Vary: Origin`; otherwise the header is absent. Never `*`, never the whole list.
- **Reading the header in the browser:** `PerformanceResourceTiming.serverTiming` needs `Timing-Allow-Origin` (above). If the client ever reads `Server-Timing` through `fetch().headers`, `CORSMiddleware` also needs `expose_headers=["Server-Timing"]`; the perf record (frozen 10.6) uses Resource Timing, so this slice does not add it.
- **Order:** added after GZip in `main.py`, so it is the outermost layer and also sees CORS preflight responses. A test sends a preflight `OPTIONS` from `http://localhost:3000` and checks it is unchanged apart from the timing headers, then a cross-origin `GET` from a configured origin (both headers present) and from an unknown origin (no `Timing-Allow-Origin`) (T1a-12).
- Applies site-wide at no cost to routes that record nothing; the UI spec reuses it for `/screen` and `/pair` (its 9.2).

### 4.12 Memory and limits

- At most two snapshots live at once (old pinned by in-flight readers, new one published). Cold partitions are shared, so the second copy is the global columns and the hot partitions only.
- Step Zero records RSS; on the 20,000-event fixture the whole snapshot (NumPy columns, the detail segments and revision fragments of 4.8.2, and the supply archive and histories of 4.6.1) must stay under 64 MB (`tracemalloc` with the NumPy domain plus RSS, measured side by side, as the research advises). Estimate: columns about 2 MB, details about 15 MB, supply histories under 1 MB (T1a-14).

---

## 5. Step Zero: profile and FZ-4 audit (before any build)

### 5.1 Profile protocol (frozen 10.1, research A-1)

- **Where:** on a copy of the owner's data. API on `100.112.66.11:8150` with `SCREENER_REFRESH_WORKER=0` and `PAIR_TRADING_COLLECTOR=0`.
- **Cold:** a fresh process, page cache stated as cold or warm.
- **Warm:** 20 calls over a fixed mix of windows (7, 14, 30, 60, 90, 180, 365 and 731 days) and scopes, after `gc.collect()` and `tracemalloc.reset_peak()`.
- **Tools:**
  - `cProfile` for call counts (catches N+1 readers).
  - `py-spy record --idle --native` for native frames (needs Administrator on Windows, `CAP_SYS_PTRACE` on Linux).
  - `tracemalloc` together with `psutil` RSS.
- **Record:** time per layer (scan and I/O, decode, pydantic, encode, helper reads), event counts per family and range, and payload bytes.

### 5.2 FZ-4 supply-archive audit (corrected, C-9)

Run as the owner's Windows user, so DPAPI decrypts, through `supply_archive.dates(SUPPLY_SOURCE)` and `unlock_measures.load_supply`. Report only dates, counts and states:

1. First and last archive date per coin; calendar gaps.
2. The granularity of `observed_at` and `fetched_at`, recorded. Neither is an archive write time: `observed_at` is the source's value time and `fetched_at` the fetch, both before the write, and each day's run file records only the run's start (`run_at`). Frozen 4.3's condition ("if the archive records a write time") is therefore not met, and `known_at` stays the end of the archive day, D+1 00:00 UTC, which is never earlier than the site could have known (PVL PV-3).
3. Archive days whose file `mtime` is more than 24 h after the day (possible backfill), listed.
4. Records missing `observed_at` or `fetched_at`, and non-positive or missing circulating supply, as counts only.
5. For each coin, `load_supply(coin, now = coin's first archive date − 1 d)` returns no value, never a later snapshot's and never 0: `unavailable-input` "no archived supply snapshot" when that date is before the archive's first day, `missing` "the source did not return this coin on <day>" when the archive already held days without the coin (CR-1a-12). Report the count of each state.

**Outcome rule:** the archive is point-in-time by construction (first write wins, own UTC date only; Facts), so `asof` size measures use it through the supply history (4.6.1). Before a coin's first archive day, `size_pct` under `asof` is `null`, never today's figure (frozen R.0 FZ-4): `unavailable-input` "no archived supply snapshot" before the archive's first day, `missing` "the source did not return this coin on <day>" after it (CR-1a-12, as Phase 06). The audit confirms this on the owner's data and records each coin's first day; item 3 (days written more than 24 h late) is expected to be empty, and any entry found is reported to the owner before PLAN closes.

### 5.3 Decisions Step Zero feeds

| Measurement | Decision |
|---|---|
| Default-range payload on owner data | Absolute ms (≤ 300 KB) or relative seconds (4.8) |
| Encoding time at the budget payload | Recorded only: `orjson` is decided (Q-1a-2); the 10 ms CPU cap (4.10) is checked on owner data |
| Collector write frequency of the hot month | 15 s hot-only debounce kept or tuned |
| Check cost (listings and stats per second, 4.4 step 2) | Kept at 1 s, or widened if a check costs more than 5 ms |
| Real event counts, 731 days, all coins | Whether the 300 KB budget needs the relative encoding |
| Dominant cold-start layer | Order of PLAN work (frozen 10.1: if the profile shows a different bottleneck, PLAN addresses it first) |

### 5.4 The research's kit

It writes only reports (to `--out-dir`) and reads the data folder, but it executes repo code and walks every file. PLAN ports it into `api/scripts/pair_trading_timeline_step_zero.py` with four changes (built 12-12-26; it also refuses the live data root):
- the supply audit goes through the codec (C-9);
- it refuses an out-dir inside the data root;
- it refuses to run while `PAIR_TRADING_COLLECTOR` is not `0`;
- a seeded test runs it on a fixture.

---

## 6. Tests mapped to the frozen criteria

| Frozen ID | Frozen criterion (summary) | Test in Slice 1a |
|---|---|---|
| TT-1 | Server compute ≤ 50 ms p95 over 200 random windows (1 to 731 days) on owner data; cold ≤ 3 s | Timed live check reading `Server-Timing` (`tot`), recorded; plus a CI smoke on the 20,000-event fixture at ≤ 50 ms p95 (not a hard gate on CI hardware) |
| TT-2 | Index slices equal brute force for 1,000 random windows, incl. spans starting before the window and `asof` masks | `test_timeline_select.py`: Hypothesis `@given` windows and `asof` values (1,000 examples in the CI profile) over a fixture with point events, short spans, five 2-year spans, open ends and revisions with ties and tombstones; boundaries `start == q1` and `end == q0` as explicit examples |
| TT-3 | One changed input file reloads only its partition; response equals a fresh full build byte for byte; `index_as_of` stated | `test_timeline_index.py`: Hypothesis `RuleBasedStateMachine` with rules add, change, same-size `os.replace`, delete, corrupt, new month file and new day folder on `tmp_path`; invariants after every step: unchanged partitions keep `id()`, the response equals a fresh manager's byte for byte, and `index_as_of` is stated; monotonic clock patched for the debounce |
| TT-4 | Stubs carry no title, link, provenance or footprint; `/timeline/events` returns the v1 `TimelineEvent` content for the same ids | `test_timeline_stubs.py`: schema field set; `/timeline/events` served from the detail store (4.8.2) with I/O patched to raise; every item passes `TimelineEvent.model_validate_json`; live items equal v1 `compose()` output field by field; payload strict JSON (no NaN or Infinity) |
| TT-5 | `effective_at` and `known_at` per table 4.3; revisions carry the archive day first seen; `known_after_event` correct | `test_timeline_time_semantics.py`: one fixture per kind; day-precision knowledge = D+1 00:00 (C-3); revisions across a gap dated on the later day |
| TT-6 | The union of ledger pages equals the window's id set for every sort and facet | Router test across sorts, facets and `asof`, on one pinned `snapshot_gen` |
| TT-67 | During a rebuild, 50 concurrent readers each see one snapshot and none waits; arrays read-only | Barrier test: 50 reader threads, one writer swapping with a generation sentinel in every array; 0 torn reads; mutation attempts raise; plus 50 concurrent `httpx.AsyncClient` calls on the ASGI app |

**Slice-internal checks (T1a), all in CI:**

| # | Check |
|---|---|
| T1a-1 | Handlers do no I/O: `open`, `os.stat` and `os.scandir` patched to raise during the three handlers (`/timeline` with `?v=2`), with `chart_health` and `lane_health` still present (served from `StatusOverlay`). Until Slice 1b, the v1 branch runs off the loop (4.10): `compose` and its encoding run on a worker thread, never the loop's thread; while a v1 request is held inside a patched `compose`, a `?v=2` request and `/api/health` complete; the v1 body is byte-identical to the sync route it replaces on the seeded fixture, and its 422 cases are unchanged |
| T1a-2 | Cold-start barrier: 50 requests before snapshot 1 share one build and all return 200 |
| T1a-3 | Refresh is single flight: concurrent pokes start one rebuild |
| T1a-4 | A fingerprint is committed only with its snapshot: a write during a build is picked up by the next check |
| T1a-5 | Corrupt or locked file keeps the last good partition with `stale` and its reason; no 500 |
| T1a-6 | Same-size, same-`mtime_ns` replacement is detected through `st_ino` (simulated on both platforms) |
| T1a-7 | Interval split: results equal across split thresholds 1 d, 30 d and 365 d (property) |
| T1a-8 | `superseded_ms`: ties, effective-date shifts, tombstones and cross-partition revisions equal a per-entity oracle (seeded, 1,000 cases) |
| T1a-9 | End-of-day rule: an archive day D is hidden at `asof` = D 23:59:59.999Z and shown at D+1 00:00Z |
| T1a-10 | `/timeline/events`: order-preserving dedupe, `missing_ids`, 422 above 200, ≤ 20 ms for 200 ids on the fixture |
| T1a-11 | No `jsonable_encoder` or `ORJSONResponse` in the timeline modules (source guard) |
| T1a-12 | `Server-Timing` grammar (W3C); exactly `snap` (with `desc="g<gen>"`), `slice`, `facets`, `ser`, `tot` in that order; metric names pass the no-verdict lists; `Timing-Allow-Origin` equals the request's origin only when configured, with `Vary: Origin`, and is absent for an unknown origin; CORS preflight unchanged apart from the timing headers |
| T1a-13 | No-verdict gate over the new models, seeded requests and response headers |
| T1a-14 | Snapshot memory on the 20,000-event fixture under 64 MB, counting columns, detail segments, revision fragments and supply histories; RSS flat over 10,000 reads with swaps |
| T1a-15 | Size at `asof`: equals Phase 06 `pct_circulating` (1e-12 relative, same state and reason) and Phase 07 `draw_scale` for every (unlock row, supply day) pair of the fake-codec fixture; `null` before a coin's first day with Phase 06's state and reason: `unavailable-input` "no archived supply snapshot" before the archive's first day, `missing` "the source did not return this coin on <day>" after it (CR-1a-12; the fixture holds a coin of each kind and a day with an unreadable member); Hypothesis property: changing or adding any supply day after `asof` changes no value at `asof` |
| T1a-16 | Projection: on one pinned snapshot, changing only `scope`, the legs, the tier or `span_h` changes only `row` and the dependent flag bits; `iflags` bits never change with the query |
| T1a-17 | Encoder equivalence: `orjson` bytes decode equal to Pydantic `dump_json` of the same model for every fixture response; `_refuse` raises on an unknown type |
| T1a-18 | CPU cap: handler body ≤ 10 ms p95 thread time on the fixture's 731-day all-coins query, live and with `asof` |
| T1a-19 | Discovery: a new month file, a new day folder and a removed file are each picked up by the next check; a hot-only change waits for the 15 s debounce, a cold or new partition reloads at once |
| T1a-20 | `/timeline/events?asof=`: rows known after `asof` are absent from `revisions[]`, the visible revision and size are those at `asof`, and an id known only after `asof` is in `missing_ids` |
| T1a-21 | Dependencies: `orjson==3.11.9` in `dependencies`, `hypothesis==6.173.2` only in the `dev` group; `uv.lock` adds no runtime package (only dev-only `hypothesis` and its dev dependency `sortedcontainers`); `uv export --frozen --no-dev` lists `orjson==3.11.9` with no platform marker |
| T1a-22 | Build I/O (PVL PV-1): on the seeded fixture a cold build opens each partition file once, opens no DuckDB connection, and calls none of the per-coin loaders of 4.2 or `conditions.build_conditions` (patched to raise); v1 output is unchanged by the pure-mapper split (existing Phase 06 and 07 tests). The cold build time is recorded on the seed, on a synthetic two-year archive (recorded, not a hard gate) and on the owner's data copy at the timed check (≤ 3 s, TT-1) |

DPAPI-dependent seeds are skipped off Windows (`sys.platform != "win32"`), as today; tests use the fake codec.

**Hypothesis profile** (`api/tests/pair_trading/conftest.py`): `ci` with `derandomize=True`, `deadline=None`, `max_examples` 200 by default (1,000 for TT-2), and `print_blob=True`, so a CI failure prints a reproducible example. A `dev` profile runs more examples locally. The example database is not committed.

---

## 7. Exit criteria to Slice 1b

1. Step Zero report filed (profile, FZ-4 audit, real counts) and the three section 5.3 decisions recorded in PLAN.
2. TT-1 to TT-6, TT-67 and T1a-1 to T1a-22 green; TT-1 and T1a-18 recorded on the owner's data copy.
3. v1 `/timeline` consumers keep working until Slice 1b switches the client. The v2 response is served at the same path behind `?v=2`, and the v1 shape stays the default until Slice 1b merges, its branch running off the event loop (4.10). This keeps `main` releasable between the two PRs.
4. All existing gates green (pytest, guards, no-verdict, tsc, vitest, E2E).

---

## 8. Risks

| Risk | Mitigation |
|---|---|
| CPU work in an `async def` handler grows past a few ms and starves the loop | Budgets enforced by TT-1; `PYTHONASYNCIODEBUG=1` in the Step Zero run flags any step over 100 ms; heavy work (footprints, Slice 6) runs on the writer or a thread |
| Windows Defender or a collector holds a file during a build | Retry, last-good partition, stated stale reason (4.4 step 5) |
| Linux move changes timestamp behaviour | `st_ino` in the fingerprint (C-8); T1a-6 on both platforms |
| A snapshot reference cycle keeps old snapshots alive | Hard rule 3 (4.3); T1a-14 |
| The cold build grows with the archive (about four day folders a day, one per source) | Ingest once (4.2, T1a-22) and the cold build recorded on a two-year synthetic archive. If a record passes 3 s: first, skip decoding a curated member whose `sha256`, recorded by the run that wrote it, equals the previous day's; then a two-stage prewarm that serves live after the newest supply day and loads the older supply days next, an `asof` request waiting for that stage (never a wrong value) |
| `?v=2` co-existence lingers | Removed in Slice 1b's PR (exit criterion 3) |
| Detail segments drift from the models (a field added to `TimelineEvent` but not to the segment builder) | Segments are produced by encoding the model itself; TT-4 validates every item against the model and v1 output |
| `orjson` meets a NumPy dtype it does not serialise (object, unsigned 64-bit) | Columns use only int64, int32, uint8, uint16 and float64; `_refuse` and T1a-17 catch anything else |
| A supply value leaks into a log or a file | Values stay in `SupplyHistory` in memory; logs and Server-Timing carry counts only (F-3); the no-verdict and secret guards scan logs in tests |
| Step Zero shows a dominant cost the design does not touch | Frozen 10.1: PLAN re-targets first |

---

## 9. Change requests to the frozen spec

All are additive or replace an implementation detail; none changes a decided owner question or an acceptance criterion.

| CR | Frozen text | Change | Why |
|---|---|---|---|
| CR-1a-1 | 10.2 "Query … `searchsorted(start, a − max_span_ms)`" | Short/long split at 30 d with a prefix-max bound (4.5) | `max_span_ms` collapses to index 0 with one open-ended or multi-year span (A-6) |
| CR-1a-2 | 10.2 fingerprint `(path, size, mtime_ns)` | Add `st_ino` when non-zero | Coarse ext4 timestamps on Debian 13 (C-8) |
| CR-1a-3 | 10.2 "each request stats the input files" | The request path does no I/O; a background check at most once per second, stale-while-revalidate; `index_as_of` states the snapshot used | Keeps disk access off the event loop (A-9) |
| CR-1a-4 | (routes unspecified) | `/timeline`, `/timeline/events`, `/timeline/ledger` are `async def` | Avoids the 40-token pool under concurrency (A-9) |
| CR-1a-5 | 7.1, 7.2 | `snapshot_gen` on all three responses; `/timeline/events` returns `{items, missing_ids}` | Paging across swaps; a stale id never fails a batch (A-12) |
| CR-1a-6 | 4.3 | Add `notice_s = effective − known` in detail, ledger and export (not in stubs) | Advance notice of scheduled events is a measured, useful quantity; frozen `publish_lag_s` unchanged (C-2) |
| CR-1a-7 | 10.2 serialization | `orjson` declared now (3.11.9, already locked) and used with `OPT_SERIALIZE_NUMPY` on the three snapshot routes; 10 ms CPU cap per request; `Server-Timing` phases `snap` (with `desc="g<gen>"`), `slice`, `facets`, `ser`, `tot` in place of `compute`, `serialize` (4.11) | Owner decision Q-1a-2; 4.7x faster than Pydantic with `.tolist()` here, and no Python object per value on the loop |
| CR-1a-8 | 4.5 "unlock values … newest revision with `known_at ≤ asof`" | Implemented by `rev_seq`, tombstones and `superseded_ms` (4.6); a removed event disappears at its tombstone | Exact and vectorised (A-7) |
| CR-1a-9 | 10.2 index columns include `size_pct` | `size_pct` and `scale` are not index columns for a finite `asof`: the snapshot keeps `tokens` and a per-coin supply history and computes them at `asof` (4.6.1); live values are precomputed | A size baked at build time leaks today's circulating supply into past views (frozen 4.5, FZ-4) |
| CR-1a-10 | 7.2 `/timeline/events?ids=…` | Adds `asof`, with the same rules as `/timeline` | Without it the inspector would show revisions and sizes known after the "as known on" date |
| CR-1a-11 | 10.2 index columns include `flags`; 7.1 `row` | The index keeps only intrinsic bits (`revised`, `known_after_event`, `open_end`); `row`, `inside_bar`, `both_legs` and `in_span` are projected per request (4.8.1). Wire columns unchanged | Those values depend on `scope`, the legs, the tier and `span_h` |
| CR-1a-12 | R.0 FZ-4 (note for RESEARCH): `unavailable-input` "no archived supply snapshot" before the first archived snapshot | Per coin, mirror Phase 06 `load_supply`: `unavailable-input` before the archive's first day; `missing` "the source did not return this coin on <day>" after it but before the coin's first day (4.6.1, 5.2 item 5, T1a-15) | Found building Step Zero: the earlier wording assumed `unavailable-input` before every coin's first day, which conflicts with T1a-15's equality with Phase 06 state and reason; the value is `null` either way |

---

## 10. Owner decisions (locked 12-12-26, 07:10; CR-1a-12 and the v1 dispatch 13:22)

| # | Question | Decision | Applied in |
|---|---|---|---|
| CR-1a-1 | 30-day short/long split with prefix max | Approved | 4.5 |
| CR-1a-2 | `st_ino` in the fingerprint | Approved | 4.2 |
| CR-1a-3 | No I/O on the request path, background check | Approved, with discovery by `scandir` of the watched folders | 4.4 |
| CR-1a-4, Q-1a-1 | `async def` snapshot routes | Approved, with the strict no-I/O test and a 10 ms p95 CPU cap | 4.10, T1a-1, T1a-18 |
| CR-1a-5 | `snapshot_gen`, `{items, missing_ids}` | Approved | 4.8 |
| CR-1a-6 | `notice_s` | Approved | 4.6 |
| CR-1a-7, Q-1a-2 | `orjson` | Declare now; `response_model` kept for OpenAPI; never `ORJSONResponse` | 4.9 |
| CR-1a-8 | `rev_seq`, tombstones, `superseded_ms` | Approved, paired with the point-in-time supply lookup | 4.6, 4.6.1 |
| Q-1a-3 | Property-test library | Hypothesis in the `dev` group | 6 |
| CR-1a-9 to CR-1a-11 | Added from the owner's audit (size at `asof`, `asof` on `/timeline/events`, per-request projection) | Required by the audit's patches | 4.6.1, 4.8, 4.8.1 |
| CR-1a-12 | Size "as known on" a date before a coin's first archive day | Approved 12-12-26 13:22: mirror Phase 06 `load_supply` exactly (`unavailable-input` before the archive's first day, `missing` after it) | 4.6.1, 5.2, T1a-15 |
| v1 dispatch | v1 branch of the shared `async def /timeline` route until Slice 1b | Owner fix 12-12-26 13:22: through `await anyio.to_thread.run_sync(...)`, encoding included | 4.10, T1a-1, 7 |

---

## Appendix: research numbers cited (as reported, not re-measured here)

- 24 partitions, 100,800 events, one hot month rebuilt: 33.5 ms, of which 0.9 ms concatenate, 11.4 ms merge sort, 19.2 ms `superseded_ms` and 2.1 ms interval index.
- Interval slicing, 100,000 events with five 2-year unlocks, rows scanned per 7-day window: `max_span_ms` 47,928 (0.073 ms), prefix max 13,807 (0.039 ms), short/long split 2,910 (0.061 ms).
- 50-thread stress with live swaps: 44,547 reads, 0 torn reads, p95 19.0 ms and p99 108.3 ms with threads; `async def` wave of 50 calls 19.5 ms; RSS 412.7 MB → 413.9 MB.
- Encoding 5,000 events: pure-Python `jsonable_encoder` walk 80.7 ms against 8.7 ms for column `.tolist()` plus `json.dumps`; `/timeline/events` 200 ids 1.4 ms.
- `superseded_ms` oracle: 100 of 100 randomized cases equal; a 90-day query over 106,958 revision rows took 0.230 ms.
