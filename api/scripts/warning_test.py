"""The test on the past: does a crowded coin announce trouble? (plan narrative-warning-test). By hand, on the PC, in this order:

    python -m api.scripts.warning_test fetch first       what the first part needs, until January 2025
    python -m api.scripts.warning_test first             the first part, once
    python -m api.scripts.warning_test fetch second      the rest, when the files of December 2026 are there (4 January 2027)
    python -m api.scripts.warning_test second            the second part, once, and only for what passed the first
    python -m api.scripts.warning_test report            both in words

Everything stays in one folder of its own (`--folder`), outside the site's data. `first` and `second` refuse to run with other code than what
stands on `main`, twice, or with other data than before. A download that breaks off goes on where it was; it stops for good at 0.9 GB."""
from __future__ import annotations

import argparse
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date, datetime, timedelta, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from urllib.parse import quote
import zipfile

import httpx
import numpy as np

from api.analytics.attention import warning_test as test

REPO = Path(__file__).resolve().parents[2]
CODE = ("api/analytics/attention/warning_test.py", "api/scripts/warning_test.py")
BUCKET, FILES = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision", "https://data.binance.vision"
CANDLES, FUNDING, POSITIONS = "data/futures/um/monthly/klines", "data/futures/um/monthly/fundingRate", "data/futures/um/daily/metrics"
BEGIN = date(2020, 11, 1)
ENDS = {"first": test.FIRST[1] + timedelta(days=7), "second": test.SECOND[1] + timedelta(days=7)}
POSITIONS_BEGIN = date(2021, 12, 5)                                  # the first Sunday in the archive, for all but Bitcoin
MOST = 900_000_000
# No coins of a project: stocks, metals, indices and currencies go by what Binance calls them; these by name, for two of them are gone from its list.
NOT_A_COIN = {"USDC", "BUSD", "TUSD", "FDUSD", "PAXG", "XAUT", "FOOTBALL", "BLUEBIRD", "BTCDOM", "DEFI"}
DAY_MS = 86_400_000


class Stop(Exception):
    pass


# ---------------------------------------------------------------- the download

class Line:
    def __init__(self, folder: Path) -> None:
        self.client = httpx.Client(timeout=60, limits=httpx.Limits(max_connections=8), headers={"User-Agent": "private-research/1.0"}, follow_redirects=True)
        self.path, self.lock = folder / "received.json", threading.Lock()
        self.received = json.loads(self.path.read_text()) if self.path.is_file() else 0

    def get(self, url: str) -> bytes | None:
        """None when there is no such file."""
        if self.received > MOST:
            raise Stop(f"{self.received / 1e6:.0f} MB received: more than was agreed")
        for wait in (0, 2, 10, 30, 60):
            time.sleep(wait)
            try:
                got = self.client.get(url)
            except httpx.HTTPError:
                continue
            if got.status_code == 404:
                return None
            if got.status_code == 200:
                with self.lock:
                    self.received += len(got.content)
                    _save(self.path, self.received)
                return got.content
        raise Stop(f"no answer for {url.split('?')[0]}")

    def names(self, prefix: str, after: str = "") -> list[str]:
        """The folders or files under a prefix of the archive."""
        out, marker = [], after
        while True:
            page = (self.get(f"{BUCKET}?delimiter=/&prefix={prefix}&marker={quote(marker)}") or b"").decode()
            out += re.findall(r"<Key>([^<]+)</Key>", page) + re.findall(r"<CommonPrefixes><Prefix>([^<]+)", page)
            more = re.search(r"<NextMarker>([^<]+)", page)
            if not more:
                return out
            marker = more[1]


def rows(raw: bytes) -> list[list[str]]:
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return list(csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8")))


def candle_days(raw: bytes) -> dict[int, tuple[float, ...]]:
    """Day since 1970: high, low, close, dollars, trades. After a market stops the archive goes on with flat bars: a day without a trade is none."""
    return {int(r[0]) // DAY_MS: (float(r[2]), float(r[3]), float(r[4]), float(r[7]), float(r[8]))
            for r in rows(raw) if r[0].isdigit() and float(r[7]) > 0 and float(r[8]) > 0}


def funding_days(raw: bytes) -> dict[int, float]:
    """Day since 1970: all payments of that day. One stamped Monday 00:00 is Monday's."""
    out: dict[int, float] = {}
    for r in rows(raw):
        if r[0].isdigit():
            day = int(r[0]) // DAY_MS
            out[day] = out.get(day, 0.0) + float(r[2])
    return out


def position(raw: bytes, sunday: date) -> tuple[float | None, ...]:
    """Open interest in coins, and the public and the large traders: the last reading of that day. The archive has an empty field or a 0 where it
    has nothing, and for most of 2022 that is so for the large traders alone: then the open interest still counts. The public and the large traders
    are only used against each other, so those two come from one and the same moment."""
    head, *body = rows(raw)
    body = sorted((r for r in body if r[head.index("create_time")].startswith(sunday.isoformat())), key=lambda r: r[head.index("create_time")], reverse=True)

    def last(*names: str) -> tuple[float | None, ...]:
        at = [head.index(n) for n in names]
        return next((tuple(float(r[c]) for c in at) for r in body if all(r[c] and float(r[c]) > 0 for c in at)), (None,) * len(at))
    return *last("sum_open_interest"), *last("count_long_short_ratio", "sum_toptrader_long_short_ratio")


def _months(until: date) -> list[str]:
    out, at = [], BEGIN
    while at <= until:
        out.append(at.strftime("%Y-%m"))
        at = (at.replace(day=28) + timedelta(days=5)).replace(day=1)
    return out


def _load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.is_file() else {}


def _save(path: Path, what: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")
    new.write_text(json.dumps(what, separators=(",", ":"), sort_keys=True))
    new.replace(path)


def excluded(line: Line) -> list[str]:
    raw = line.get("https://fapi.binance.com/fapi/v1/exchangeInfo")
    if raw is None:
        raise Stop("no list of markets")
    listed = json.loads(raw)["symbols"]
    return sorted({s["symbol"] for s in listed if s.get("underlyingType") != "COIN"} | {f"{n}USDT" for n in NOT_A_COIN})


def fetch(folder: Path, part: str, say=print) -> None:
    line, months = Line(folder), _months(ENDS[part])
    if not (folder / "excluded.json").is_file():
        _save(folder / "excluded.json", excluded(line))              # from names only, before anything is calculated
    out = set(_load(folder / "excluded.json"))
    markets = sorted(m for p in line.names(CANDLES + "/") if (m := p.rstrip("/").split("/")[-1]).endswith("USDT") and m not in out)

    def month_files(market: str) -> None:
        path = folder / "days" / f"{market}.json"
        have = _load(path) or {"candles": {}, "funding": {}, "done": []}
        for what, prefix, read in (("candles", f"{CANDLES}/{market}/1d/", candle_days), ("funding", f"{FUNDING}/{market}/", funding_days)):
            for key in line.names(prefix):
                name = key.split("/")[-1]
                found = re.search(r"(\d{4}-\d\d)\.zip$", name)
                if found and found[1] in months and name not in have["done"] and (raw := line.get(f"{FILES}/{key}")):
                    have[what] |= {str(d): v for d, v in read(raw).items()}
                    have["done"].append(name)
        _save(path, have)

    with ThreadPoolExecutor(8) as pool:
        for n, _ in enumerate(pool.map(month_files, markets), 1):
            if n % 100 == 0 or n == len(markets):
                say(f"{n} of {len(markets)} markets, {line.received / 1e6:.0f} MB", flush=True)

    p, wanted = panel(folder, ENDS[part]), {}
    for sunday in test.sundays(test.POSITIONS_FROM, test.FIRST[1] if part == "first" else test.SECOND[1]):
        for coin in test.week(p, sunday).coins:
            wanted.setdefault(p.markets[coin], set()).update(sunday - timedelta(days=7 * k) for k in range(5))

    def positions(item: tuple[str, set[date]]) -> None:
        market, days = item
        path = folder / "positions" / f"{market}.json"
        have = _load(path)
        for day in sorted(days):
            if day.isoformat() not in have and day >= POSITIONS_BEGIN:
                raw = line.get(f"{FILES}/{POSITIONS}/{market}/{market}-metrics-{day}.zip")
                have[day.isoformat()] = position(raw, day) if raw else None
        _save(path, have)

    with ThreadPoolExecutor(8) as pool:
        for n, _ in enumerate(pool.map(positions, sorted(wanted.items())), 1):
            if n % 50 == 0 or n == len(wanted):
                say(f"positions: {n} of {len(wanted)} markets, {line.received / 1e6:.0f} MB", flush=True)
    views(folder, line, markets, ENDS[part])
    say(f"ready: {line.received / 1e6:.0f} MB in all; data until {ENDS[part]}", flush=True)


def coin_of(market: str) -> str:
    return re.sub(r"^(1000000|1000|1M)(?=[A-Z])", "", market[:-4])


def views(folder: Path, line: Line, markets: Iterable[str], until: date) -> None:
    articles = json.loads((REPO / "api/data/wiki_articles.json").read_text(encoding="utf-8"))
    for market in markets:
        title = articles.get(coin_of(market))
        path = folder / "views" / f"{market}.json"
        have = _load(path)
        if not isinstance(title, str) or have.get("until", "") >= until.isoformat():
            continue
        since = date.fromisoformat(have["until"]) + timedelta(days=1) if have else BEGIN      # what the first part used stays as it was
        raw = line.get("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
                       f"{quote(title.replace(' ', '_'), safe='')}/daily/{since:%Y%m%d}/{until:%Y%m%d}")
        seen = {f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}-{i['timestamp'][6:8]}": i["views"] for i in json.loads(raw)["items"]} if raw else {}
        _save(path, {"until": until.isoformat(), "views": seen | have.get("views", {})})
        time.sleep(0.5)


# ---------------------------------------------------------------- the data as one table

def panel(folder: Path, until: date) -> test.Panel:
    """Days from November 2020 until `until`, nothing later, whatever else is in the folder."""
    paths = sorted((folder / "days").glob("*.json"))
    shape = ((until - BEGIN).days + 1, len(paths))
    epoch, made = (BEGIN - date(1970, 1, 1)).days, {n: np.full(shape, np.nan) for n in
                                                    ("high", "low", "close", "dollars", "trades", "funding", "open_interest", "public", "large", "views")}
    for j, path in enumerate(paths):
        days = _load(path)
        for day, values in days["candles"].items():
            if 0 <= (i := int(day) - epoch) < shape[0]:
                for name, value in zip(("high", "low", "close", "dollars", "trades"), values):
                    made[name][i, j] = value
        for day, value in days["funding"].items():
            if 0 <= (i := int(day) - epoch) < shape[0]:
                made["funding"][i, j] = value
        for day, values in _load(folder / "positions" / path.name).items():
            if values and 0 <= (i := (date.fromisoformat(day) - BEGIN).days) < shape[0]:
                for name, value in zip(("open_interest", "public", "large"), values):
                    made[name][i, j] = np.nan if value is None else value
        for day, value in _load(folder / "views" / path.name).get("views", {}).items():
            if 0 <= (i := (date.fromisoformat(day) - BEGIN).days) < shape[0]:
                made["views"][i, j] = value
    return test.Panel(BEGIN, tuple(p.stem for p in paths), **made)


def digest(p: test.Panel, weeks: list[test.Week]) -> str:
    """Of everything a part reads: which coins, every sign, every control and every outcome of every week."""
    h = hashlib.sha256()
    for w in weeks:
        h.update(f"{w.sunday} {' '.join(p.markets[c] for c in w.coins)} {w.gone} {w.stopped}".encode())
        for x in (w.controls, *(w.signs[k] for k in sorted(w.signs)), *(w.outcome[k] for k in sorted(w.outcome))):
            h.update(np.where(np.isfinite(x), x, np.nan).astype("<f8").tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------- the two parts, each once

def code_on_main() -> str:
    """The commit of `main` whose code runs here; anything else is refused."""
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)
    git("fetch", "-q", "origin", "main")
    if git("diff", "--quiet", "origin/main", "--", *CODE).returncode or git("ls-files", "--others", "--", *CODE).stdout.strip():
        raise Stop("the code is not that of main")
    return git("rev-parse", "origin/main").stdout.strip()


def _once(folder: Path, part: str) -> Path:
    if (path := folder / f"{part}.json").exists():
        raise Stop(f"the {part} part was calculated already, on {_load(path)['at']}; it is calculated once")
    return path


def _weeks(p: test.Panel, span: tuple[date, date]) -> list[test.Week]:
    return [test.week(p, s) for s in test.sundays(*span)]


def _about(weeks: list[test.Week]) -> dict:
    return {"weeks": len(weeks), "coins gone on Sunday": sum(w.gone for w in weeks), "coins stopped in the week": sum(w.stopped for w in weeks),
            "coins with": {s: float(np.mean([np.isfinite(w.signs[s]).sum() for w in weeks])) for s in (*test.SIGNS, test.SHOWN_APART)},
            "falls": float(np.nanmean(np.concatenate([w.outcome["fall", test.COUNTINGS[0]] for w in weeks])))}


def first(folder: Path) -> dict:
    path, commit = _once(folder, "first"), code_on_main()
    p = panel(folder, ENDS["first"])
    weeks = _weeks(p, test.FIRST)
    out = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": commit, "digest": digest(p, weeks), **test.first(weeks), "about": _about(weeks)}
    _save(path, out)
    return out


def second(folder: Path) -> dict:
    before = _load(folder / "first.json")
    if not before:
        raise Stop("the first part comes first")
    path, commit = _once(folder, "second"), code_on_main()
    p = panel(folder, ENDS["second"])
    weeks = _weeks(p, (test.FIRST[0], test.SECOND[1]))
    if digest(p, [w for w in weeks if w.sunday <= test.FIRST[1]]) != before["digest"]:
        raise Stop("the data of the first part is not what it was")
    if not np.isfinite(p.close[p.row(ENDS["second"])]).any():
        raise Stop("the last week is not there yet")
    out = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "commit": commit, "digest": digest(p, weeks), **test.second(weeks, before["passed"]),
           "about": _about([w for w in weeks if w.sunday >= test.SECOND[0]])}
    _save(path, out)
    return out


def report(folder: Path) -> str:
    lines = []
    for part in ("first", "second"):
        found = _load(folder / f"{part}.json")
        if not found:
            lines.append(f"{part} part: not calculated")
            continue
        lines.append(f"{part} part, {found['at']}, commit {found['commit'][:8]}, data {found['digest'][:12]}: {found['about']}")
        for name, v in (found.get("all", {}).get(test.COUNTINGS[0], {}) | found["seen"][test.COUNTINGS[0]] | found["apart"]).items():
            lines.append(f"  {name:16} {v['mean']:+.4f} +- {1.96 * v['error']:.4f}  p {v['p']:.4f}  {v['weeks']} weeks" + (f"  Holm {v['holm']:.4f}" if "holm" in v else "")
                         + (f"  top tenth {v['top_tenth']:+.4f}, error {v['error_with']:.5f} with it and {v['error_without']:.5f} without" if "top_tenth" in v else ""))
        lines.append(f"  {'passed' if part == 'first' else 'WORKS'}: {', '.join(found['passed' if part == 'first' else 'works']) or 'nothing'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The warning test on the past")
    parser.add_argument("what", choices=["fetch", "first", "second", "report"])
    parser.add_argument("part", nargs="?", choices=["first", "second"])
    parser.add_argument("--folder", type=Path, default=Path("D:/warning-test-data"))
    args = parser.parse_args(argv)
    args.folder.mkdir(parents=True, exist_ok=True)
    try:
        if args.what == "fetch":
            if not args.part:
                parser.error("fetch first, or fetch second")
            fetch(args.folder, args.part)
        elif args.what != "report":
            {"first": first, "second": second}[args.what](args.folder)
        if args.what != "fetch":
            print(report(args.folder))
    except Stop as e:
        print(f"STOPPED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
