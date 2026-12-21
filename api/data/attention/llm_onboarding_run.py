"""Daily pass and apply for LLM narrative onboarding (FR-1, FR-13..FR-15, FR-20, FR-21; Phases 5 and 7).

`Runner` holds every outside effect as an injected callable (provider client, Telegram API, fetchers, clock,
alert), so tests run with fakes and no network. Order of a pass: mode/pause gate, availability, expiry sweep,
queued deliveries, held re-checks, definitions (FR-20), narrative keywords (FR-21), then coins (FR-1).

Apply never calls a model, a repository command, a subprocess or the network: it re-checks (V13) and writes the
approved-choices files all-or-nothing (`llm_onboarding_overlay.apply_all`), or in `shadow` records `would_apply` only.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, time as dtime, timedelta, timezone
from typing import Any, Callable

from api.data.attention import llm_onboarding_evidence as ev
from api.data.attention import llm_onboarding_overlay as ov
from api.data.attention import llm_onboarding_prompts as pr
from api.data.attention import llm_onboarding_record as rec_mod
from api.data.attention import llm_onboarding_store as st
from api.data.attention import llm_onboarding_validate as va
from api.data.attention.llm_onboarding_record import K
from api.data.attention import onboarding_settings, onboarding_store, trends_keywords, web_queries
from api.data.attention.llm_onboarding_settings import Settings
from api.data.telegram_notifier import BRUSSELS_TZ, is_quiet_hours_brussels

logger = logging.getLogger(__name__)
WIKI_OWNER_PATH = onboarding_settings.SETTINGS_PATH.parent / "wiki_articles.json"
MAX_INVALID_BEFORE_ALERT = 3


def _owner_wiki() -> dict:
    try:
        doc = json.loads(WIKI_OWNER_PATH.read_text(encoding="utf-8"))
        return {k: v for k, v in doc.items() if isinstance(v, str)} if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


@dataclass
class Deps:
    settings: Settings
    client: Any = None                                       # LlmClient
    api: Any = None                                          # TelegramBotApi-like
    chat_id: str | None = None
    alert: Callable[[str], None] = lambda text: None
    fetch_detail: Callable[[str], dict | None] = lambda coin_id: None
    fetch_wiki: Callable[[str], dict | None] = lambda title: None
    fetch_wiki_state: Callable[[str], str] = lambda title: "ok"
    trends_verdict: Callable[[str, str, str], str] = lambda symbol, kind, value: "untested"
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)
    # Re-reads the settings file when it changes (the bot passes llm_onboarding_settings.current); None = fixed.
    settings_loader: Callable[[], tuple[Settings, str]] | None = None
    heartbeat: Callable[[], None] = lambda: None             # called per item and before every provider call


@dataclass
class PassResult:
    ran: bool = False
    reason: str = ""
    outcome: str = "ran"
    created: list[str] = field(default_factory=list)
    sent: list[str] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
    entries: list[dict[str, Any]] = field(default_factory=list)
    candidates: list[dict[str, Any]] = field(default_factory=list)
    stops: list[str] = field(default_factory=list)
    delivery: dict[str, str] = field(default_factory=dict)
    sweep_entries: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None

    @property
    def skip_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for e in self.entries:
            if e["kind"] in ("skip", "note"):
                k = e["key"]
                counts[k] = counts.get(k, 0) + 1
        return counts

    @property
    def counts(self) -> dict[str, int]:
        return rec_mod.derive_counts(self.candidates)

    def skip(
        self,
        key: str,
        *,
        symbol: str = "",
        stage: str = "",
        detail: str = "",
        outcome: str = "skipped",
    ) -> str:
        K.require(key)
        self.entries.append({"kind": "skip", "key": key, "symbol": symbol, "stage": stage, "detail": detail})
        if symbol:
            self.candidates.append(
                {"symbol": symbol, "stage": stage, "outcome": outcome, "skip_key": key, "detail": detail}
            )
        return key

    def stop(self, key: str, *, reason: str = "", stage: str = "", detail: str = "") -> str:
        K.require(key)
        self.entries.append({"kind": "stop", "key": key, "symbol": "", "stage": stage, "detail": detail})
        self.stops.append(key)
        return reason or key

    def note_key(self, key: str, *, rec_id: str | None = None, detail: str = "", at: str = "") -> str:
        K.require(key)
        self.entries.append({"kind": "note", "key": key, "symbol": "", "stage": "", "detail": detail})
        if rec_id is not None:
            self.delivery[rec_id] = key
        if key.startswith(("deliver:", "sweep:")):
            self.sweep_entries.append({"at": at, "key": key, "id": rec_id or "", "detail": detail})
        return key

    def record_candidate(
        self,
        symbol: str,
        *,
        stage: str,
        outcome: str,
        skip_key: str | None = None,
        detail: str = "",
    ) -> None:
        self.candidates.append(
            {"symbol": symbol, "stage": stage, "outcome": outcome, "skip_key": skip_key, "detail": detail}
        )


class Runner:
    def __init__(self, deps: Deps):
        self.d = deps
        self._alerted: set[str] = set()

    # --- helpers ---------------------------------------------------------------------------------------------------
    @property
    def s(self) -> Settings:
        """Current settings: re-read on file change when a loader is set (an invalid file means mode off)."""
        if self.d.settings_loader is not None:
            self.d.settings = self.d.settings_loader()[0]
        return self.d.settings

    def beat(self) -> None:
        try:
            self.d.heartbeat()
        except Exception:  # noqa: BLE001 - a heartbeat failure never stops the pass
            logger.warning("llm onboarding heartbeat failed")

    def now(self) -> datetime:
        return self.d.clock()

    def alert(self, text: str, once_key: str | None = None) -> None:
        if once_key is not None:
            if once_key in self._alerted:
                return
            self._alerted.add(once_key)
        try:
            self.d.alert(text)
        except Exception:  # noqa: BLE001 - an alert failure never stops the pass
            logger.warning("llm onboarding alert failed")

    def discovery_doc(self) -> dict:
        from api.analytics.attention import narratives
        return narratives.load_narratives()

    def names(self) -> dict[str, str]:
        return {n["id"]: n["name"] for n in self.discovery_doc()["narratives"]}

    def excluded_definitions(self) -> set[str]:
        out = set()
        req = st.requeued().get("definition", {})
        for nid in self.names():
            rej = [r for r in st.records_for("definition", nid) if r["state"] == "rejected"
                   and r["history"][-1]["at"] > req.get(nid, "")]
            if len(rej) > self.s.definition_redraft_limit:
                out.add(nid)
        return out

    def allowed_ids(self) -> list[str]:
        defs = ov.approved_definitions()
        return [i for i in self.names() if i in defs]

    def offered(self) -> list[tuple[str, str]]:
        names = self.names()
        return [(i, names[i]) for i in self.allowed_ids()]

    def coin_context(self, symbol: str, coingecko_id: str, name: str) -> va.CoinContext:
        from api.data.attention import onboarding_resolver
        km = trends_keywords.safe_load_merged()[0]
        owner_km = trends_keywords.safe_load()[0]
        owner_wiki = _owner_wiki()
        wiki, _ = onboarding_resolver.merge_wiki(owner_wiki, onboarding_store.read_json("wiki_articles_auto.json"))
        hint = onboarding_store.read_json("narrative_proposals.json") or {}
        hint_ids = {h.get("narrative") for h in (hint.get("coins") or {}).get(symbol, []) if isinstance(h, dict)}
        return va.CoinContext(
            symbol=symbol, coingecko_id=coingecko_id, name=name, allowed_ids=self.allowed_ids(),
            placed=set(web_queries.placed_symbols()), site_class=self.site_class(symbol, coingecko_id),
            hint_ids={h for h in hint_ids if h}, keywords=km, owner_trends=set(owner_km.entries) if owner_km else set(),
            wiki_titles={k: v for k, v in wiki.items() if v}, owner_wiki=set(owner_wiki),
            wiki_page=self.d.fetch_wiki, trends_verdict=self.d.trends_verdict,
            wiki_state=self.d.fetch_wiki_state)

    def _owner_rules(self) -> dict:
        try:
            from api.analytics.attention import discovery
            return discovery.load_config().get("universe_rules") or {}
        except Exception:  # noqa: BLE001
            return {}

    def site_class(self, symbol: str, coingecko_id: str) -> str:
        from api.data.attention import coin_class
        led, _ = onboarding_store.read_ledger()
        cfg, _ = onboarding_settings.safe_load()
        e = (led or {}).get("coins", {}).get(coingecko_id) or {}
        cls, _ = coin_class.effective_class(
            symbol, e.get("class", "unknown"), e.get("class_source", "auto"),
            self._owner_rules(), cfg, coin_class.overlay_classes(),
        )
        return cls

    def _today_brussels(self) -> str:
        return self.now().astimezone(BRUSSELS_TZ).date().isoformat()

    # --- delivery (FR-8, AC-26, SG-11, D11) --------------------------------------------------------------------------
    def deliver_after(self) -> datetime | None:
        local = self.now().astimezone(BRUSSELS_TZ)
        hh, mm = (int(x) for x in self.s.quiet_delivery.split(":"))
        delivery_t = dtime(hh, mm)
        if local.hour >= 23:
            day = local.date() + timedelta(days=1)
            return datetime.combine(day, delivery_t, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
        if local.time() < delivery_t:
            return datetime.combine(local.date(), delivery_t, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)
        return None

    def deliver(self, rec: dict, res: PassResult | None = None) -> bool:
        """proposed -> sent now, or queue for the quiet-hours delivery time. Never sends a record twice."""
        if res is None:
            res = PassResult()
        now_iso = st.now_iso(self.now())
        if rec["state"] != "proposed":
            res.note_key(K.deliver_not_proposed, rec_id=rec["id"], at=now_iso)
            return False
        due = st.parse_iso(rec["telegram"].get("deliver_after"))
        if due is None:
            later = self.deliver_after()
            if later is not None:
                st.update(rec, telegram={**rec["telegram"], "deliver_after": st.now_iso(later)})
                res.note_key(K.deliver_queued_quiet, rec_id=rec["id"], at=now_iso)
                return False
        elif self.now() < due:
            res.note_key(K.deliver_not_due, rec_id=rec["id"], at=now_iso)
            return False
        if self.d.api is None or not self.d.chat_id:
            res.note_key(K.deliver_no_telegram, rec_id=rec["id"], at=now_iso)
            return False
        from api.data.attention import llm_onboarding_telegram as tg
        rec["mode_at_send"] = self.s.mode
        rec["expires_at"] = st.expires_at(self.now(), self.s.expiry_days)
        try:
            text, markup = tg.render(rec, self)
        except tg.CardTooLargeError:
            st.transition(rec, "invalid", actor="system", reason="too-large", now=self.now())
            res.note_key(K.deliver_too_large, rec_id=rec["id"], at=now_iso)
            return False
        try:
            mid = self.d.api.send_message(self.d.chat_id, text, markup)
        except Exception as exc:  # noqa: BLE001 - stay proposed, retried next pass (FR-8, B5)
            logger.warning("llm onboarding send failed: %s", getattr(exc, "code", type(exc).__name__))
            res.note_key(K.deliver_send_failed, rec_id=rec["id"], at=now_iso)
            return False
        st.transition(rec, "sent", actor="system", reason="delivered", now=self.now(),
                      telegram={**rec["telegram"], "message_id": mid})
        if rec.get("migrated"):
            res.note_key(K.deliver_migrated, rec_id=rec["id"], at=now_iso)
            return True
        if rec["kind"] == "pair":
            res.note_key(K.deliver_pair, rec_id=rec["id"], at=now_iso)
            return True
        res.note_key(K.deliver_new, rec_id=rec["id"], at=now_iso)
        return True

    def edit_outcome(self, rec: dict, text: str) -> None:
        mid = rec.get("telegram", {}).get("message_id")
        if self.d.api is None or not self.d.chat_id or not mid:
            return
        try:
            self.d.api.edit_message_text(self.d.chat_id, mid, text, None)
        except Exception:  # noqa: BLE001
            logger.warning("llm onboarding edit failed")

    def _build_record(
        self,
        res: PassResult,
        *,
        started_at: str,
        ledger_day: str | None,
        ledger_stale: bool,
        attempt: int,
    ) -> dict[str, Any]:
        return {
            "day": self._today_brussels(),
            "started_at": started_at,
            "ended_at": st.now_iso(self.now()),
            "outcome": res.outcome,
            "ledger_day": ledger_day,
            "ledger_stale": ledger_stale,
            "attempt": attempt,
            "counts": res.counts,
            "skip_counts": res.skip_counts,
            "candidates": list(res.candidates),
            "stops": list(res.stops),
            "error": res.error,
        }

    # --- the daily pass ----------------------------------------------------------------------------------------------
    def run_daily(
        self,
        *,
        ledger_day: str | None = None,
        ledger_stale: bool = False,
        attempt: int = 1,
        ledger_not_ready: bool = False,
    ) -> PassResult:
        res = PassResult()
        started_at = st.now_iso(self.now())
        try:
            from api.data.attention import wikipedia
            wikipedia.set_hourly_cap(self.s.wikimedia_hourly_cap)
            if self.s.mode == "off":
                res.reason = "mode off"
                res.outcome = "mode_off"
                res.stop(K.run_mode_off)
                return res
            if st.paused():
                res.reason = "paused"
                res.outcome = "paused"
                res.stop(K.run_paused)
                return res
            if ledger_not_ready:
                res.reason = "ledger not ready"
                res.outcome = "ledger_not_ready"
                self.sweep(res)
                res.stop(K.run_ledger_not_ready)
                return res
            client = self.d.client
            if client is not None:
                usable = 0
                for p in self.s.enabled_providers:
                    state, _ = client.check_available(p)
                    if state in ("withdrawn", "missing"):
                        client.withdrawn.add(p.name)
                        self.alert(f"LLM model {p.model} is {state} on {p.name}; skipped", once_key=f"avail:{p.name}")
                    elif state != "no-key":
                        usable += 1
                if usable == 0:
                    self.alert("no LLM provider is usable; no proposals today", once_key="avail:none")
                    res.reason = "no provider"
                    res.outcome = "no_provider"
                    self.sweep(res)
                    res.stop(K.run_no_provider)
                    return res
            res.ran = True
            if ledger_stale:
                res.outcome = "ledger_stale"
                res.note_key(K.run_ledger_stale)
            self.sweep(res)
            if client is None:
                res.stop(K.run_no_client)
                return res
            stop = self.definitions(res) or self.keywords(res) or self.coins(res)
            if stop:
                res.reason = stop
            else:
                self.backlog(res)
        except Exception as exc:  # noqa: BLE001 - central error conversion (AC-A1)
            logger.exception("llm onboarding: daily pass raised")
            res.outcome = "error"
            res.error = type(exc).__name__
            res.reason = res.stop(K.run_error(exc))
            self.alert(f"LLM onboarding pass failed ({type(exc).__name__})", once_key="run:error")
        finally:
            try:
                rec_mod.write_record(
                    self._build_record(
                        res,
                        started_at=started_at,
                        ledger_day=ledger_day,
                        ledger_stale=ledger_stale,
                        attempt=attempt,
                    )
                )
            except Exception:  # noqa: BLE001 - record write must not mask pass result
                logger.warning("llm onboarding: failed to write pass record")
        return res

    def migrate_stuck(self, res: PassResult) -> int:
        """Idempotent per-pass migration of `held` and `needs_naming` records to `proposed` (AC-A7, OQ-3)."""
        now = self.now()
        now_iso = st.now_iso(now)
        all_recs = st.all_records()
        stuck = [r for r in all_recs if r["state"] in ("held", "needs_naming")]
        if not stuck:
            return 0
        stuck.sort(key=lambda r: (r["history"][0]["at"] if r.get("history") else "", r["id"]))
        local = now.astimezone(BRUSSELS_TZ)
        hh, mm = (int(x) for x in self.s.quiet_delivery.split(":"))
        delivery_t = dtime(hh, mm)
        d0 = local.date() if local.time() < delivery_t else (local.date() + timedelta(days=1))

        # Count unsent already-migrated records per Brussels calendar day to keep <= 3/day across partial runs
        day_counts: dict[str, int] = {}
        for r in all_recs:
            if r["state"] == "proposed" and r.get("migrated"):
                da = st.parse_iso((r.get("telegram") or {}).get("deliver_after"))
                if da is not None:
                    dkey = da.astimezone(BRUSSELS_TZ).date().isoformat()
                    day_counts[dkey] = day_counts.get(dkey, 0) + 1

        moved = 0
        for rec in stuck:
            offset = 0
            while True:
                cand_day = d0 + timedelta(days=offset)
                cand_iso = cand_day.isoformat()
                if day_counts.get(cand_iso, 0) < 3:
                    day_counts[cand_iso] = day_counts.get(cand_iso, 0) + 1
                    break
                offset += 1
            deliver_at = datetime.combine(cand_day, delivery_t, tzinfo=BRUSSELS_TZ).astimezone(timezone.utc)

            if (rec.get("telegram") or {}).get("message_id"):
                self.edit_outcome(
                    rec,
                    f"Proposal {rec['id']}: your earlier pick was not applied; "
                    f"{rec['symbol']} is coming back as a new card.",
                )

            prop = dict(rec.get("proposal") or {})
            val = dict(rec.get("validation") or {})
            ctx = self.coin_context(rec["symbol"], rec.get("coingecko_id", ""), rec.get("name", ""))
            gt = prop.get("google_trends")
            t_state = va.recheck_trends(rec["symbol"], rec.get("name", ""), gt, ctx)
            t_verdict = (
                ctx.trends_verdict(rec["symbol"], gt["kind"], gt["value"])
                if (gt and t_state in ("confirmed", "unconfirmed"))
                else None
            )
            flags = [fl for fl in val.get("flags", []) if not fl.startswith("trends-unconfirmed")]
            dropped = list(val.get("dropped_parts", []))
            if prop.get("wikipedia_title"):
                kept_wiki, wiki_drop, wiki_flags = va.recheck_wiki(
                    rec["symbol"], rec.get("name", ""), prop.get("wikipedia_title"), ctx
                )
                prop["wikipedia_title"] = kept_wiki
                if wiki_drop and wiki_drop not in dropped:
                    dropped.append(wiki_drop)
                for wf in wiki_flags:
                    if wf not in flags:
                        flags.append(wf)
            val.update({
                "trends_state": t_state,
                "trends_verdict": t_verdict or val.get("trends_verdict") or "untested",
                "flags": flags,
                "dropped_parts": dropped,
            })

            st.transition(
                rec,
                "proposed",
                actor="system",
                reason="Trends no longer holds",
                now=now,
                decision=None,
                picking=None,
                held_since=None,
                migrated=True,
                proposal=prop,
                validation=val,
                telegram={"nonce": st.new_nonce(), "message_id": None, "deliver_after": st.now_iso(deliver_at)},
            )
            res.note_key(K.sweep_migrated, rec_id=rec["id"], at=now_iso)
            moved += 1
        return moved

    def _check_invalid_files(self, res: PassResult, now_iso: str) -> None:
        """Read every approved file and alert once per bad (mtime_ns, size) across restarts (D20)."""
        for name in ov.FILES:
            ov.read_approved(name)
        invalid = set(ov.invalid_files())
        marker_path = ov.state_dir() / "alerted_files.json"
        try:
            raw = json.loads(marker_path.read_text(encoding="utf-8"))
            marker = raw if isinstance(raw, dict) else {}
        except (OSError, ValueError):
            marker = {}
        updated = {k: v for k, v in marker.items() if k in invalid}
        for name in sorted(invalid):
            sk = ov._stat_key(ov.approved_path(name))
            stat_list = [sk[0], sk[1]] if sk is not None else [0, 0]
            if updated.get(name) != stat_list:
                self.alert(f"LLM onboarding approved file invalid: {name} (keeping last known good).")
                res.note_key(K.sweep_file_invalid, at=now_iso)
                updated[name] = stat_list
        if updated != marker or (updated and not marker_path.exists()):
            ov._write_bytes(ov.encode(updated), marker_path)

    def sweep(self, res: PassResult) -> None:
        """Migration of legacy held/needs_naming records, invalid-file alert, expiry, deliveries, approval finish."""
        self.migrate_stuck(res)
        now = self.now()
        now_iso = st.now_iso(now)
        self._check_invalid_files(res, now_iso)
        for rec in st.all_records():
            exp = st.parse_iso(rec.get("expires_at"))
            if rec["state"] in ("sent", "picking") and exp and now >= exp:
                st.transition(rec, "expired", actor="system", reason="no decision in time", now=now)
                self.edit_outcome(rec, f"Proposal {rec['id']}: expired (no decision within {self.s.expiry_days} days).")
                res.note_key(K.sweep_expired, rec_id=rec["id"], at=now_iso)
            elif rec["state"] == "proposed":
                if self.deliver(rec, res=res):
                    res.sent.append(rec["id"])
            elif rec["state"] == "approved":
                self.apply_safely(rec)   # AC-9: an approval interrupted before apply is finished, never stranded
                res.note_key(K.sweep_approval_finished, rec_id=rec["id"], at=now_iso)

    def apply_safely(self, rec: dict) -> dict:
        """apply_decision; any exception ends the record in `failed` with one alert (never left `approved`)."""
        try:
            return self.apply_decision(rec)
        except Exception as exc:  # noqa: BLE001
            logger.exception("llm onboarding: apply raised")
            fresh = st.load(rec["id"]) or rec
            if fresh["state"] != "approved":
                return fresh
            return self._fail(fresh, f"apply error ({type(exc).__name__})")

    # --- definitions (FR-20) -----------------------------------------------------------------------------------------
    def _call(self, kind: str, msgs: list[dict], schema: dict, item_key: str):
        self.beat()
        r = self.d.client.complete(kind, msgs, schema, item_key)
        for a in r.alerts:
            self.alert(a, once_key=f"llm:{a}")
        if not r.ok and r.error in ("budget-exhausted", "neuron-cap", "over-limit", "no-provider"):
            return r, r.error
        return r, None

    def _members(self, nid: str) -> list[dict]:
        led, _ = onboarding_store.read_ledger()
        by_symbol = {e["symbol"]: cid for cid, e in ((led or {}).get("coins") or {}).items()}
        from api.analytics.attention import narratives
        owner = narratives.load_narratives(narratives.NARRATIVES_PATH)
        syms = [c["symbol"] for n in owner["narratives"] if n["id"] == nid for c in n["coins"]]
        out = []
        for s in syms:
            cid = by_symbol.get(s)
            detail = self.d.fetch_detail(cid) if cid else None
            if detail and (detail.get("description") or detail.get("categories")):
                out.append({"symbol": s, "description": detail.get("description", ""),
                            "categories": detail.get("categories", [])})
            if len(out) >= ev.DEFINITION_MEMBERS:
                break
        return out

    def definitions(self, res: PassResult) -> str | None:
        defs = ov.approved_definitions()
        excluded = self.excluded_definitions()
        names = self.names()
        all_symbols = {c["symbol"] for n in self.discovery_doc()["narratives"] for c in n["coins"]}
        for nid, name in names.items():
            self.beat()
            if nid in defs or st.open_for("definition", nid):
                res.skip(K.def_done_or_open, symbol=nid, stage="def")
                continue
            if nid in excluded:
                self.alert(f"Definition for {name} ({nid}) rejected more than {self.s.definition_redraft_limit} "
                           f"times; excluded until 'requeue def:{nid}'.", once_key=f"defx:{nid}")
                res.skip(K.def_excluded, symbol=nid, stage="def")
                continue
            members = self._members(nid)
            if not members:
                res.skip(K.def_no_members, symbol=nid, stage="def")
                continue
            pack = ev.build_definition_pack(nid, name, members)
            prev = [r for r in st.records_for("definition", nid) if r["state"] == "rejected"]
            redraft = prev[-1]["decision"] if prev else None
            r, stop = self._call("definition", pr.definition_messages(pack, redraft), pr.definition_schema(nid),
                                 f"def:{nid}")
            if stop:
                return res.stop(K.stop_for(stop), reason=stop, stage="def")
            if not r.ok and r.error != "invalid":
                res.skip(K.def_provider_error, symbol=nid, stage="def", detail=str(r.error or ""))
                continue
            v = va.validate_definition(r.data, pack, all_symbols=all_symbols) if r.ok else None
            rec = st.create("definition", nid, now=self.now(), mode=self.s.mode, provider=r.provider, model=r.model,
                            prompt_version=pr.PROMPT_VERSION, evidence_pack=pack, evidence_sha256=ev.pack_sha256(pack),
                            raw_answer_sha256=r.raw_sha256, redraft_count=len(prev), name=name)
            res.created.append(rec["id"])
            if v is None or not v.ok:
                st.transition(rec, "invalid", actor="system", reason=(v.reasons[0] if v else r.reason or "V1 schema"),
                              now=self.now(), validation={"reasons": v.reasons if v else [r.reason]})
                res.skip(K.def_invalid, symbol=nid, stage="def", outcome="def:invalid")
                continue
            st.update(rec, proposal=v.proposal, validation={"passed": v.passed, "flags": v.flags})
            if self.deliver(rec, res=res):
                res.sent.append(rec["id"])
        return None

    # --- narrative keywords (FR-21) ----------------------------------------------------------------------------------
    def keywords(self, res: PassResult) -> str | None:
        from api.analytics.narrative import narrative_config
        inverse = {h: d for d, h in self.s.correspondence.items()}
        defs = ov.approved_definitions()
        loaded = narrative_config.load_all_narratives()
        other = {k.casefold() for n in loaded for k in n["keywords"]}
        for n in narrative_config.pending_narratives():
            self.beat()
            hid = n["id"]
            definition = defs.get(inverse.get(hid, ""))
            if not definition:
                res.skip(K.kw_no_definition, symbol=hid, stage="kw")
                continue
            if st.open_for("narrative-keyword", hid):
                res.skip(K.kw_open, symbol=hid, stage="kw")
                continue
            prev = [r for r in st.records_for("narrative-keyword", hid) if r["state"] == "rejected"]
            if len(prev) > self.s.definition_redraft_limit:
                res.skip(K.kw_excluded, symbol=hid, stage="kw")
                continue
            cands = [c for c in (f"{n['label']} crypto", f"crypto {n['label']}".lower()) if trends_keywords.is_valid_term(c)]
            pack = ev.build_keyword_pack(hid, n["label"], definition, cands)
            r, stop = self._call("narrative-keyword", pr.keyword_messages(pack, prev[-1]["decision"] if prev else None),
                                 pr.keyword_schema(hid), f"kw:{hid}")
            if stop:
                return res.stop(K.stop_for(stop), reason=stop, stage="kw")
            if not r.ok and r.error != "invalid":
                res.skip(K.kw_provider_error, symbol=hid, stage="kw", detail=str(r.error or ""))
                continue
            v = va.validate_keyword(r.data, pack, owner_keywords=n["keywords"], other_keywords=other) if r.ok else None
            rec = st.create("narrative-keyword", hid, now=self.now(), mode=self.s.mode, provider=r.provider,
                            model=r.model, prompt_version=pr.PROMPT_VERSION, evidence_pack=pack,
                            evidence_sha256=ev.pack_sha256(pack), raw_answer_sha256=r.raw_sha256,
                            redraft_count=len(prev), label=n["label"])
            res.created.append(rec["id"])
            if v is None or not v.ok:
                st.transition(rec, "invalid", actor="system", reason=(v.reasons[0] if v else r.reason or "V1 schema"),
                              now=self.now(), validation={"reasons": v.reasons if v else [r.reason]})
                res.skip(K.kw_invalid, symbol=hid, stage="kw", outcome="kw:invalid")
                continue
            st.update(rec, proposal=v.proposal, validation={"passed": v.passed, "flags": v.flags})
            if self.deliver(rec, res=res):
                res.sent.append(rec["id"])
        return None

    def slots_used(self, day: str) -> int:
        """Daily shared card cap count: coin/pair records created on `day` + migrated proposed due on `day`."""
        used = 0
        for r in st.all_records():
            if r["kind"] in ("coin", "pair"):
                created_day = st.parse_iso(r["history"][0]["at"]).astimezone(BRUSSELS_TZ).date().isoformat()
                if created_day == day:
                    used += 1
                    continue
            if r.get("migrated") and r["state"] == "proposed":
                da = st.parse_iso((r.get("telegram") or {}).get("deliver_after"))
                if da is not None and da.astimezone(BRUSSELS_TZ).date().isoformat() == day:
                    used += 1
        return used

    # --- coins (FR-1) ------------------------------------------------------------------------------------------------
    def eligible(self, res: PassResult | None = None) -> list[tuple[str, str, dict]]:
        """(coin id, symbol, ledger entry) oldest first (`first_seen`, then symbol), capped by today's remaining slots."""
        if res is None:
            res = PassResult()
        if not self.allowed_ids():
            res.skip(K.coin_no_allowed_narratives, stage="coin")
            return []
        led, _ = onboarding_store.read_ledger()
        if not led:
            res.skip(K.coin_ledger_missing, stage="coin")
            return []
        cfg, _ = onboarding_settings.safe_load()
        placed = set(web_queries.placed_symbols())
        req = st.requeued().get("coin", {})
        today = self._today_brussels()
        made_today = self.slots_used(today)
        from api.data.attention import coin_class
        owner_rules = self._owner_rules()
        ov_cls = coin_class.overlay_classes()
        out = []
        for cid, e in led["coins"].items():
            sym = e["symbol"]
            cls, _ = coin_class.effective_class(
                sym, e["class"], e.get("class_source", "auto"), owner_rules, cfg, ov_cls,
            )
            if e["state"] != "member":
                res.skip(K.coin_not_member(e["state"]), symbol=sym, stage="coin")
                continue
            if cls not in ("normal", "unknown"):
                res.skip(K.coin_class(cls), symbol=sym, stage="coin")
                continue
            if sym in placed:
                res.skip(K.coin_already_placed, symbol=sym, stage="coin")
                continue
            after = req.get(sym, "")
            recs = [r for r in st.records_for("coin", sym) if r["history"][0]["at"] > after]
            blocking = next((r["state"] for r in recs if r["state"] in st.BLOCKING), None)
            if blocking is not None:
                res.skip(K.coin_blocking(blocking), symbol=sym, stage="coin")
                continue
            if any(st.parse_iso(r["history"][0]["at"]).astimezone(BRUSSELS_TZ).date().isoformat() == today
                   for r in recs):
                res.skip(K.coin_attempted_today, symbol=sym, stage="coin")
                continue   # one attempt per coin per day; an invalid answer is retried on a later day
            if sum(r["state"] == "expired" for r in recs) >= 2:
                res.skip(K.coin_expired_twice, symbol=sym, stage="coin")
                continue
            entry_out = {**e, "class_pending": True} if cls == "unknown" else e
            out.append((cid, sym, entry_out))
        out.sort(key=lambda t: (t[2].get("first_seen") or "", t[1]))
        slots = max(0, self.s.max_coins_per_day - made_today)
        kept = out[:slots]
        for _, sym, ent in kept:
            if ent.get("class_pending"):
                res.note_key(K.coin_class_card, detail=sym)
        for _, sym, _ in out[slots:]:
            res.skip(K.coin_daily_cap, symbol=sym, stage="coin")
        return kept

    def coins(self, res: PassResult) -> str | None:
        gate_noted = False
        enr_coins = (onboarding_store.read_json("enrichment.json") or {}).get("coins") or {}
        for cid, sym, entry in self.eligible(res=res):
            self.beat()
            detail = self.d.fetch_detail(cid)
            if not detail:
                res.skip(K.coin_detail_unavailable, symbol=sym, stage="coin")
                continue
            name = detail.get("name") or sym
            ctx = self.coin_context(sym, cid, name)
            if ctx.site_class not in ("normal", "unknown"):
                res.skip(K.coin_site_class(ctx.site_class), symbol=sym, stage="coin")
                continue
            wiki_title = ctx.wiki_titles.get(sym) or name
            page = self.d.fetch_wiki(wiki_title)
            if not gate_noted and self.d.fetch_wiki_state(wiki_title) == "gate_closed":
                res.note_key(K.stop_gate_closed)
                gate_noted = True
            km = ctx.keywords
            from api.data.attention import trends_candidates
            groups = trends_candidates.candidate_groups(sym, (km.entries.get(sym) if km else None),
                                                        query_name=name, coingecko_id=cid,
                                                        ambiguous=km.ambiguous if km else frozenset())
            cands = [t for g in groups for t in g.terms]
            hint = (onboarding_store.read_json("narrative_proposals.json") or {}).get("coins", {}).get(sym, [])
            names = self.names()
            defs = ov.approved_definitions()
            pack = ev.build_coin_pack(sym, cid, name=name, detail=detail, wiki=page,
                                      narratives=[{"id": i, "name": names[i], "definition": defs[i]}
                                                  for i in ctx.allowed_ids],
                                      hint=[h for h in hint if isinstance(h, dict)], site_class=ctx.site_class,
                                      trends_candidates=cands)
            if ev.forbidden_content(pack):
                logger.warning("llm onboarding: evidence pack for %s refused (forbidden content)", sym)
                res.skip(K.coin_forbidden_content, symbol=sym, stage="coin")
                continue
            r, stop = self._call("coin", pr.coin_messages(pack), pr.coin_schema(ctx.allowed_ids), f"coin:{sym}")
            if stop:
                return res.stop(K.stop_for(stop), reason=stop, stage="coin")
            if not r.ok and r.error != "invalid":
                res.skip(K.coin_provider_error, symbol=sym, stage="coin", detail=str(r.error or ""))
                continue
            v = va.validate_coin(r.data, pack, ctx) if r.ok else None
            class_pending = bool(entry.get("class_pending") or ctx.site_class == "unknown")
            rec = st.create("coin", sym, now=self.now(), mode=self.s.mode, coingecko_id=cid, name=name,
                            member_since=entry.get("first_seen"), class_pending=class_pending,
                            provider=r.provider, model=r.model,
                            prompt_version=pr.PROMPT_VERSION, evidence_pack=pack,
                            evidence_sha256=ev.pack_sha256(pack), raw_answer_sha256=r.raw_sha256)
            res.created.append(rec["id"])
            if v is None or not v.ok:
                reasons = v.reasons if v else [r.reason or "V1 schema"]
                st.transition(rec, "invalid", actor="system", reason=reasons[0], now=self.now(),
                              validation={"reasons": reasons})
                n_invalid = sum(x["state"] == "invalid" for x in st.records_for("coin", sym))
                if n_invalid >= MAX_INVALID_BEFORE_ALERT:
                    self.alert(f"{sym}: the model answer failed validation {n_invalid} times; check by hand.",
                               once_key=f"invalid:{sym}")
                res.skip(K.coin_invalid, symbol=sym, stage="coin", outcome="coin:invalid", detail=reasons[0])
                continue
            validation = {"passed": v.passed, "flags": v.flags, "dropped_parts": v.dropped_parts,
                          "trends_verdict": v.trends_verdict, "trends_state": v.trends_state}
            enr = enr_coins.get(cid) if isinstance(enr_coins, dict) else None
            st.update(rec, proposal=v.proposal, validation=validation, enrichment=enr)
            if enr is None:
                res.note_key(K.coin_no_enrichment, detail=sym)
            if self.deliver(rec, res=res):
                res.sent.append(rec["id"])
            dkey = res.delivery.get(rec["id"])
            if dkey in K.COIN_DELIVERY:
                res.record_candidate(sym, stage="coin", outcome=K.COIN_DELIVERY[dkey])
        return None

    def backlog(self, res: PassResult) -> None:
        """Pair-identity backlog for already-placed members without a verified bar market (AC-B10)."""
        led, _ = onboarding_store.read_ledger()
        if not led:
            res.skip(K.coin_ledger_missing, stage="backlog")
            return
        from api.data.attention import enrichment_probe
        from api.data.pair_trading import collector, identity
        placed = set(web_queries.placed_symbols())
        reg = identity.load_registry()
        bar_sources = collector.collected_sources()
        enr_coins = (onboarding_store.read_json("enrichment.json") or {}).get("coins") or {}
        req = st.requeued().get("pair", {})
        today = self._today_brussels()
        candidates = sorted(
            ((cid, e) for cid, e in led["coins"].items() if e.get("state") == "member" and e.get("symbol") in placed),
            key=lambda item: (item[1].get("first_seen") or "", item[1]["symbol"]),
        )
        for cid, e in candidates:
            sym = e["symbol"]
            coin_reg = identity._entry(reg, cid)
            has_bar = coin_reg is not None and any(
                m.status == "verified" and m.valid_to is None and m.source_id in bar_sources
                for m in coin_reg.markets
            )
            if has_bar:
                res.skip(K.backlog_not_needed, symbol=sym, stage="backlog")
                continue
            after = req.get(sym, "")
            recs = [r for r in st.records_for("pair", sym) if r["history"][0]["at"] > after]
            if any(r["state"] in st.BLOCKING for r in recs):
                res.skip(K.backlog_pair_open, symbol=sym, stage="backlog")
                continue
            if any(st.parse_iso(r["history"][0]["at"]).astimezone(BRUSSELS_TZ).date().isoformat() == today
                   for r in recs):
                res.skip(K.coin_attempted_today, symbol=sym, stage="backlog")
                continue
            if sum(r["state"] == "expired" for r in recs) >= 2:
                res.skip(K.coin_expired_twice, symbol=sym, stage="backlog")
                continue
            enr = enr_coins.get(cid) if isinstance(enr_coins, dict) else None
            if not isinstance(enr, dict) or enrichment_probe.new_rows(enr, reg) == 0:
                res.skip(K.backlog_no_proposal, symbol=sym, stage="backlog")
                continue
            if self.slots_used(today) >= self.s.max_coins_per_day:
                res.skip(K.backlog_cap, symbol=sym, stage="backlog")
                continue
            rec = st.create(
                "pair", sym, now=self.now(), mode=self.s.mode, coingecko_id=cid,
                member_since=e.get("first_seen"),
                proposal={"markets": list(enr.get("markets") or [])},
                enrichment=enr,
            )
            res.created.append(rec["id"])
            if self.deliver(rec, res=res):
                res.sent.append(rec["id"])
            dkey = res.delivery.get(rec["id"])
            outcome = K.PAIR_DELIVERY.get(dkey) or K.COIN_DELIVERY.get(dkey)
            if outcome:
                res.record_candidate(sym, stage="backlog", outcome=outcome)

    # --- apply (FR-13, FR-14) ---------------------------------------------------------------------------------------
    def provenance(self, rec: dict) -> str:
        how = "owner-picked" if (rec.get("decision") or {}).get("action") == "pick" else "owner-approved"
        return f"{how} via Telegram {self.now().date().isoformat()}, proposal {rec['id']}"

    def _current(self, name: str) -> dict:
        return ov.read_approved(name) or ov.empty(name)

    @staticmethod
    def _open_earlier_part(rec: dict, list_name: str) -> bool:
        """True when an earlier part (same initial seed, lower batch letter) of `list_name` is still open."""
        prop = rec.get("proposal") or {}
        batch = str(prop.get("batch_id") or "")
        if not prop.get("initial") or len(batch) < 2 or not batch[-1].isalpha():
            return False                               # a one-part list (id ends in its date) has no earlier part
        stem, letter = batch[:-1], batch[-1]
        for other in st.all_records():
            op = other.get("proposal") or {}
            ob = str(op.get("batch_id") or "")
            if (other.get("id") != rec.get("id") and other.get("state") in st.OPEN and op.get("initial")
                    and op.get("list") == list_name and ob[:-1] == stem and ob[-1:].isalpha() and ob[-1:] < letter):
                return True
        return False

    def class_metadata_change(
        self,
        rec: dict,
        *,
        class_obj: dict | None = None,
        include_enrichment: bool = False,
    ) -> dict | None:
        """Shared merge helper for `coin_metadata.json`: keeps any stored confirmed class and updates only new fields."""
        import copy as _copy

        sym = rec["symbol"]
        cur = self._current(ov.COIN_METADATA)
        existing = _copy.deepcopy((cur.get("entries") or {}).get(sym) or {})
        cid = rec.get("coingecko_id") or existing.get("coin_id")
        if not cid:
            return None
        merged = dict(existing)
        merged["coin_id"] = cid
        merged["proposal_id"] = rec["id"]
        merged["decided_at"] = st.now_iso(self.now())
        if class_obj is not None:
            merged["class"] = class_obj
        if include_enrichment and isinstance(rec.get("enrichment"), dict):
            enr = rec["enrichment"]
            merged["defillama_slug"] = enr.get("defillama_slug")
            merged["contracts"] = list(enr.get("contracts") or [])
            merged["repos"] = list(enr.get("repos") or [])
        return {**cur, "entries": {**cur["entries"], sym: merged}}

    def apply_class(self, rec: dict, value: str, kind: str) -> bool:
        """Single write path for class confirmation on a still-open coin card (A2-4)."""
        now_iso = st.now_iso(self.now())
        class_obj = {
            "value": value,
            "kind": kind,
            "reason": "owner class decision via Telegram",
            "decided_by": "owner",
            "decided_at": now_iso,
        }
        doc = self.class_metadata_change(rec, class_obj=class_obj)
        if doc is None:
            self.alert(f"Class apply failed for proposal {rec['id']} ({rec['symbol']}): missing coin_id")
            return False
        st.update(rec, class_apply={"result": "pending", "at": now_iso})
        if self.s.mode != "live":
            sym = rec["symbol"]
            would = {ov.COIN_METADATA: {"entries": {sym: doc["entries"][sym]}}}
            st.update(rec, class_apply={"result": "recorded_shadow", "at": now_iso, "would_apply": would})
            return True
        result = ov.apply_all({ov.COIN_METADATA: doc})
        if not result.ok:
            err = result.error or "write failed"
            st.update(rec, class_apply={"result": "failed", "at": now_iso, "error": err[:200]})
            self.alert(f"Class apply failed for proposal {rec['id']} ({rec['symbol']}): {err}"[:400])
            return False
        st.update(rec, class_apply={"result": "applied", "at": now_iso, "files": result.files})
        return True

    def pair_identity_change(self, rec: dict) -> tuple[dict | None, list[str]]:
        """Build updated `pair_identity.json` doc from `rec["enrichment"]` (snapshot only) minus committed rows."""
        enr = rec.get("enrichment") if isinstance(rec.get("enrichment"), dict) else None
        raw_markets = list((enr or {}).get("markets") or (rec.get("proposal") or {}).get("markets") or [])
        if not raw_markets:
            return None, []
        cid = rec.get("coingecko_id")
        sym = rec["symbol"]
        if not cid:
            return None, []
        from api.data.pair_trading import identity, sources
        from api.scripts import pair_trading_identity_probe as probe_mod

        committed = identity.load_registry(overlay=False)
        alt_ids = {aid for c in committed.coins.values() for aid in c.alt_ids}
        if cid in alt_ids:
            return None, [f"pair_identity skipped: {cid} collides with a committed alt_id (needs owner alt_id edit)"]
        known_sources = sources.load()
        committed_doc = committed.model_dump()
        verified_rows = []
        for m in raw_markets:
            if not isinstance(m, dict) or m.get("status") != "verified":
                continue
            if m.get("source_id") not in known_sources:
                continue
            row = {k: v for k, v in m.items() if k != "price_diff_pct"}
            verified_rows.append(row)
        if not verified_rows:
            return None, []
        proposal_doc = {
            "coins": {
                cid: {
                    "symbol": sym,
                    "alt_ids": [],
                    "lineage": [],
                    "markets": verified_rows,
                }
            }
        }
        approved_keys = {(cid, m["source_id"], m["market"]) for m in verified_rows}
        for d in probe_mod.differences(committed_doc, proposal_doc):
            if d["kind"] == "coin-added" and d["key"][0] == cid:
                approved_keys.add(tuple(d["key"]))
        merged_reg = probe_mod.apply_approved(committed_doc, proposal_doc, approved_keys)
        comm_coin = committed.coins.get(cid)
        comm_keys = {(m.source_id, m.market) for m in comm_coin.markets} if comm_coin else set()
        new_mkts = [
            m for m in (merged_reg.get("coins", {}).get(cid, {}).get("markets") or [])
            if m.get("status") == "verified" and (m.get("source_id"), m.get("market")) not in comm_keys
        ]
        if not new_mkts:
            return None, []
        cur = self._current(ov.PAIR_IDENTITY)
        existing = (cur.get("entries") or {}).get(cid) or {}
        have = {(m.get("source_id"), m.get("market")) for m in (existing.get("markets") or []) if isinstance(m, dict)}
        combined = list(existing.get("markets") or []) + [
            m for m in new_mkts if (m.get("source_id"), m.get("market")) not in have
        ]
        entry = {
            "symbol": sym,
            "markets": combined,
            "proposal_id": rec["id"],
            "decided_at": st.now_iso(self.now()),
        }
        return {**cur, "entries": {**cur["entries"], cid: entry}}, []

    def coin_changes(self, rec: dict, narratives: list[str]) -> tuple[dict[str, dict], list[str], list[str]]:
        """(changes, failures, notes) for a coin approval or owner pick. Only choices + provenance are written."""
        p = rec["proposal"]
        sym, prov = rec["symbol"], self.provenance(rec)
        ctx = self.coin_context(sym, rec.get("coingecko_id", ""), rec.get("name", sym))
        fails = va.recheck_for_apply(p, narratives, ctx)
        notes: list[str] = []
        day = self.now().date().isoformat()
        disc = self._current(ov.DISCOVERY)
        disc = {**disc, "entries": [e for e in disc["entries"] if e["symbol"] != sym] + [
            {"symbol": sym, "narrative_id": nid, "primary": i == 0, "provenance": prov}
            for i, nid in enumerate(narratives)]}
        changes = {ov.DISCOVERY: disc}
        hid = self.s.correspondence.get(narratives[0]) if narratives else None
        if hid:
            hist = self._current(ov.HISTORY)
            coins = {k: list(v) for k, v in hist["coins"].items()}
            if sym not in coins.setdefault(hid, []):
                coins[hid].append(sym)
            changes[ov.HISTORY] = {**hist, "coins": coins,
                                   "provenance": {**hist["provenance"], f"{hid}:{sym}": prov}}
        else:
            notes.append(f"not tracked on /narrative history ({narratives[0] if narratives else '-'} has no "
                         f"history narrative)")
        meta_doc = self.class_metadata_change(rec, include_enrichment=True)
        if meta_doc is not None:
            changes[ov.COIN_METADATA] = meta_doc
        action = (rec.get("decision") or {}).get("action")
        if action != "approve_narrative":
            pi_doc, pi_notes = self.pair_identity_change(rec)
            notes.extend(pi_notes)
            if pi_doc is not None:
                changes[ov.PAIR_IDENTITY] = pi_doc
        gt = p.get("google_trends")
        km = ctx.keywords
        trends_state = va.recheck_trends(sym, rec.get("name", sym), gt, ctx)
        if gt and trends_state == "confirmed":
            entry = {gt["kind"]: gt["value"], "label": rec.get("name", sym)[:60] or sym, "source": prov,
                     "resolved_at": day}
            if gt["kind"] == "term" and km and sym in km.ambiguous:
                entry["approved"] = gt["value"]
            tr = self._current(ov.TRENDS)
            changes[ov.TRENDS] = {**tr, "entries": {**tr["entries"], sym: entry}}
        elif gt and trends_state == "unconfirmed":
            static_why = va.trends_static(sym, rec.get("name", sym), gt, km)
            reason = static_why or ctx.trends_verdict(sym, gt["kind"], gt["value"]) or "unconfirmed"
            notes.append(f"Trends not confirmed at apply: {reason}")
        if p.get("wikipedia_title") and sym not in ctx.owner_wiki and sym not in ctx.wiki_titles:
            wk = self._current(ov.WIKI)
            changes[ov.WIKI] = {**wk, "entries": {**wk["entries"], sym: {
                "title": p["wikipedia_title"], "source": prov, "resolved_at": day}}}
        # onboarding_approve preconditions against the merged view after this change
        try:
            q = web_queries.load_merged()
            has_query = sym in q.coins
        except Exception:  # noqa: BLE001
            has_query = False
        if not has_query:
            name = rec.get("name") or sym
            if web_queries.NAME_RE.fullmatch(name):
                qd = self._current(ov.QUERIES)
                changes[ov.QUERIES] = {**qd, "entries": {**qd["entries"], sym: {
                    "name": name, "cashtag_only": True, "source": prov, "resolved_at": day}}}
            else:
                fails.append("no usable query name for the coin")
        status = trends_keywords.keyword_status(km, sym)
        if status not in ("topic", "term") and ov.TRENDS not in changes and not any(
            n.startswith("Trends not confirmed at apply:") for n in notes
        ):
            notes.append("Trends not confirmed at apply: no usable Google Trends keyword")
        return changes, fails, notes

    def apply_decision(self, rec: dict) -> dict:
        """approved -> recorded_shadow | applied | failed. Idempotent: only an `approved` record is applied."""
        if rec["state"] != "approved":
            return rec
        now, mode = self.now(), self.s.mode
        now_iso = st.now_iso(now)
        kind = rec["kind"]
        st.update(rec, apply={"result": "pending", "at": now_iso})
        if kind == "dex-contracts":
            exp = st.parse_iso(rec.get("expires_at")) if rec.get("expires_at") else None
            if exp is not None and now >= exp:
                return self._fail(rec, "dex-contracts batch expired")
            from api.data.attention import dex_contracts
            merged = dex_contracts.merged_metadata_doc(self._current(ov.COIN_METADATA), rec["proposal"], decided_at=now_iso)
            changes = {ov.COIN_METADATA: merged}
            if mode != "live":
                return self._shadow(rec, changes)
            return self._finish(rec, ov.apply_all(changes))
        if kind in ("channel-list", "feed-list"):
            exp = st.parse_iso(rec.get("expires_at")) if rec.get("expires_at") else None
            if exp is not None and now >= exp:
                return self._fail(rec, f"{kind} batch expired")
            from api.data.attention import voice_lists
            # The proposal names its list (telegram, news, youtube_channels, farcaster_channels); a channel-list
            # card must never write a YouTube or Farcaster batch into the Telegram overlay.
            list_name = str(rec["proposal"].get("list") or ("telegram" if kind == "channel-list" else "news"))
            if list_name not in voice_lists.LIST_TO_OVERLAY or voice_lists.LIST_TO_KIND.get(list_name) != kind:
                return self._fail(rec, f"{kind} batch names unknown list {list_name!r}")
            overlay_name = voice_lists.LIST_TO_OVERLAY[list_name]
            try:
                merged = voice_lists.merged_doc(list_name, self._current(overlay_name), rec["proposal"], decided_at=now_iso)
            except ValueError as exc:
                # An initial list longer than one card is split into parts a, b, ... with the canaries in part a.
                # Approving a later part first must not fail it: it stays approved and the sweep applies it once
                # the part holding the canaries has landed (21-12-26: yt-20261221b was approved 11 s before a).
                if str(exc).startswith("canary") and self._open_earlier_part(rec, list_name):
                    st.update(rec, apply={"result": "waiting", "at": now_iso, "reason": "earlier list part still open"})
                    return rec
                return self._fail(rec, str(exc))
            changes = {overlay_name: merged}
            if mode != "live":
                return self._shadow(rec, changes)
            return self._finish(rec, ov.apply_all(changes))
        if kind == "definition":
            cur = self._current(ov.DEFINITIONS)
            doc = {**cur, "definitions": {**cur["definitions"], rec["narrative_id"]: {
                "text": rec["proposal"]["definition"], "proposal_id": rec["id"], "approved_at": now_iso}}}
            result = ov.apply_all({ov.DEFINITIONS: doc})
            return self._finish(rec, result, notes=["definition stored (feeds the model prompt only)"])
        if kind == "narrative-keyword":
            hid = rec["history_narrative_id"]
            from api.analytics.narrative import narrative_config
            entry = next((n for n in narrative_config.pending_narratives() if n["id"] == hid), None)
            words = [k["value"] for k in rec["proposal"]["keywords"]]
            if entry is None:
                return self._fail(rec, "V15 the narrative already has keywords")
            hist = self._current(ov.HISTORY)
            changes = {ov.HISTORY: {**hist, "keywords": {**hist["keywords"], hid: words},
                                    "provenance": {**hist["provenance"], f"{hid}:keyword": self.provenance(rec)}}}
            if mode != "live":
                return self._shadow(rec, changes)
            return self._finish(rec, ov.apply_all(changes))
        decision = rec.get("decision") or {}
        if decision.get("action") == "exclude":
            cls_val = decision.get("class_value") or "stablecoin"
            class_obj = {
                "value": cls_val,
                "kind": "excluded",
                "reason": decision.get("reason_code") or "wrong-class",
                "decided_by": "owner",
                "decided_at": now_iso,
            }
            meta_doc = self.class_metadata_change(rec, class_obj=class_obj)
            if meta_doc is None:
                return self._fail(rec, "missing coin_id for class exclusion")
            changes = {ov.COIN_METADATA: meta_doc}
            if mode != "live":
                return self._shadow(rec, changes)
            return self._finish(rec, ov.apply_all(changes))
        if kind == "pair":
            pi_doc, notes = self.pair_identity_change(rec)
            if pi_doc is None:
                return self._fail(rec, "no verified pair identity rows to apply")
            changes: dict[str, dict] = {ov.PAIR_IDENTITY: pi_doc}
            meta_doc = self.class_metadata_change(rec, include_enrichment=True)
            if meta_doc is not None:
                changes[ov.COIN_METADATA] = meta_doc
            if mode != "live":
                return self._shadow(rec, changes, notes)
            return self._finish(rec, ov.apply_all(changes), notes)
        picked = decision.get("picked")
        p = rec["proposal"]
        narratives = ([picked["primary"], *picked["secondaries"]] if picked else
                      [p["primary_narrative"]["id"], *[s["id"] for s in p["secondary_narratives"]]])
        changes, fails, notes = self.coin_changes(rec, narratives)
        if fails:
            return self._fail(rec, "; ".join(fails))
        if mode != "live":
            return self._shadow(rec, changes, notes)
        return self._finish(rec, ov.apply_all(changes), notes)

    def _shadow(self, rec: dict, changes: dict, notes: list[str] | None = None) -> dict:
        sym = rec.get("symbol")
        cid = rec.get("coingecko_id")
        would: dict[str, dict] = {}
        for name, doc in changes.items():
            if name == ov.COIN_METADATA and sym and sym in (doc.get("entries") or {}):
                would[name] = {"entries": {sym: doc["entries"][sym]}}
            elif name == ov.PAIR_IDENTITY and cid and cid in (doc.get("entries") or {}):
                would[name] = {"entries": {cid: doc["entries"][cid]}}
            elif name in (ov.TELEGRAM_CHANNELS, ov.NEWS_SOURCES) and isinstance(rec.get("proposal"), dict):
                p = rec["proposal"]
                would[name] = {
                    "batch_id": p.get("batch_id"),
                    "add": sorted((p.get("add") or {}).keys()),
                    "remove": list(p.get("remove") or []),
                    "update": sorted((p.get("update") or {}).keys()),
                }
            else:
                would[name] = doc
        st.transition(rec, "recorded_shadow", actor="system", reason="shadow: recorded only", now=self.now(),
                      apply={"at": st.now_iso(self.now()), "result": "recorded_shadow", "files": [],
                             "would_apply": would, "notes": notes or []})
        self.edit_outcome(rec, f"Proposal {rec['id']}: recorded (SHADOW), nothing changed on the site."
                          + "".join(f"\n{n}" for n in notes or []))
        return rec

    def _fail(self, rec: dict, why: str) -> dict:
        st.transition(rec, "failed", actor="system", reason=why[:200], now=self.now(),
                      apply={"at": st.now_iso(self.now()), "result": "failed", "files": [], "would_apply": None,
                             "error": why[:200]})
        self.alert(f"Apply failed for proposal {rec['id']} ({st.subject(rec)}): {why}"[:400])
        self.edit_outcome(rec, f"Proposal {rec['id']}: failed: {why}"[:400])
        return rec

    def _finish(self, rec: dict, result: ov.ApplyResult, notes: list[str] | None = None) -> dict:
        if not result.ok:
            return self._fail(rec, result.error or "write failed")
        st.transition(rec, "applied", actor="system", reason="applied", now=self.now(),
                      apply={"at": st.now_iso(self.now()), "result": "applied", "files": result.files,
                             "would_apply": None, "notes": notes or []})
        label = "Owner pick applied" if (rec.get("decision") or {}).get("action") == "pick" else "Applied"
        self.edit_outcome(rec, f"Proposal {rec['id']}: {label}." + "".join(f"\n{n}" for n in notes or []))
        return rec
