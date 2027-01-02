"""The warning test's download, its order and its seals (T8). No archive is asked."""
from __future__ import annotations

from datetime import date, timedelta
import io
import json
import zipfile

import numpy as np
import pytest

from api.analytics.attention import warning_test as test
from api.scripts import warning_test as script

MONDAY = date(2024, 3, 4)


def zipped(text: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("x.csv", text)
    return out.getvalue()


def stamp(day: date, seconds: int = 0) -> int:
    return ((day - date(1970, 1, 1)).days * 86_400 + seconds) * 1000


def test_candles_with_and_without_a_head():
    line = f"{stamp(MONDAY)},1,3,0.5,2,10,{stamp(MONDAY, 86_399)},20,7,5,10,0\n"
    want = {(MONDAY - date(1970, 1, 1)).days: (3.0, 0.5, 2.0, 20.0, 7.0)}
    assert script.candle_days(zipped(line)) == want == script.candle_days(zipped("open_time,open,high,low,close,volume,close_time,quote_volume,count,a,b,c\n" + line))


def test_a_flat_bar_after_the_end_is_no_day():
    line = "{},1,1,1,1,{},0,{},{},0,0,0\n"
    assert script.candle_days(zipped(line.format(stamp(MONDAY), 0, 0, 0) + line.format(stamp(MONDAY) + 86_400_000, 5, 5, 0))) == {}


def test_a_payment_of_monday_midnight_is_mondays():
    sunday = MONDAY - timedelta(days=1)
    got = script.funding_days(zipped("calc_time,funding_interval_hours,last_funding_rate\n" + "".join(
        f"{at},8,{rate}\n" for at, rate in ((stamp(sunday), 1), (stamp(sunday, 57_600) + 3, 2), (stamp(MONDAY) + 5, 4)))))
    assert list(got.values()) == [3.0, 4.0]


def test_the_last_reading_of_sunday_and_the_two_ratios_from_one_moment():
    sunday = MONDAY - timedelta(days=1)
    head = "create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio\n"
    text = head + f"{MONDAY} 00:00:00,X,9,9,9,9,9,9\n{sunday} 23:50:00,X,5,50,7,2,3,1\n{sunday} 23:55:00,X,0.00000000,0,7,,4,1\n{sunday} 23:54:00,X,6,60,7,,3,1\n{sunday} 00:00:00,X,1,1,1,1,1,1\n"
    assert script.position(zipped(text), sunday) == (6.0, 3.0, 2.0) and script.position(zipped(head), sunday) == (None, None, None)
    large_missing = head + f"{sunday} 23:55:00,X,6,60,,,3,\n"
    assert script.position(zipped(large_missing), sunday) == (6.0, None, None)


@pytest.mark.parametrize("market, coin", [("1000PEPEUSDT", "PEPE"), ("1000000MOGUSDT", "MOG"), ("1MBABYDOGEUSDT", "BABYDOGE"), ("BTCUSDT", "BTC"), ("1INCHUSDT", "1INCH"), ("1000XUSDT", "X")])
def test_names(market, coin):
    assert script.coin_of(market) == coin


class Archive:
    """Six markets from 2020 on, one of them a stock, one that stops in 2022."""
    def __init__(self) -> None:
        self.asked: list[str] = []
        self.received, self.views = 0, None

    def names(self, prefix: str, after: str = "") -> list[str]:
        if prefix == script.CANDLES + "/":
            return [f"{prefix}{m}/" for m in ("AAUSDT", "BBUSDT", "TSLAUSDT", "DEADUSDT", "AAUSDC", "BBUSDT_240628")]
        market = prefix.rstrip("/").removesuffix("/1d").split("/")[-1]
        months = script._months(date(2022, 3, 31) if market == "DEADUSDT" else date(2025, 3, 31))
        return [f"{prefix}{market}-{'1d' if '/1d/' in prefix else 'fundingRate'}-{m}.zip" for m in months]

    def get(self, url: str) -> bytes | None:
        self.asked.append(url)
        if "exchangeInfo" in url:
            return json.dumps({"symbols": [{"symbol": "TSLAUSDT", "underlyingType": "EQUITY"}, {"symbol": "AAUSDT", "underlyingType": "COIN"}]}).encode()
        if "pageviews" in url:
            a, b = (date(int(x[:4]), int(x[4:6]), int(x[6:])) for x in url.split("/")[-2:])
            return self.views and json.dumps({"items": [{"timestamp": f"{a + timedelta(days=i):%Y%m%d}00", "views": self.views} for i in range((b - a).days + 1)]}).encode()
        if "metrics" in url:
            day = url[-14:-4]
            if day < "2022-12-01":                                   # as in the real archive: nothing of the large traders
                return zipped(f"create_time,symbol,sum_open_interest,count_long_short_ratio,sum_toptrader_long_short_ratio\n{day} 23:55:00,X,7,2,\n")
            return None if day == "2023-01-01" else zipped("create_time,symbol,sum_open_interest,count_long_short_ratio,sum_toptrader_long_short_ratio\n" + f"{day} 23:55:00,X,6,2,3\n")
        month = date.fromisoformat(url[-11:-4] + "-01")
        days = [d for i in range(31) if (d := month + timedelta(days=i)).month == month.month]
        if "fundingRate" in url:
            return zipped("".join(f"{stamp(d)},8,0.0001\n" for d in days))
        return zipped("".join(f"{stamp(d)},1,{3 + d.day % 5},0.5,{2 + d.day % 3},10,0,{20 + d.day},7,5,10,0\n" for d in days))


@pytest.fixture
def folder(tmp_path, monkeypatch):
    archive = Archive()
    monkeypatch.setattr(script, "Line", lambda f: archive)
    monkeypatch.setattr(script.time, "sleep", lambda s: None)
    monkeypatch.setattr(script, "code_on_main", lambda: "c" * 40)
    (tmp_path / "repo/api/data").mkdir(parents=True)
    (tmp_path / "repo/api/data/wiki_articles.json").write_text('{"AA": "An_article"}')
    monkeypatch.setattr(script, "REPO", tmp_path / "repo")
    archive.views = 5
    script.fetch(tmp_path, "first", say=lambda *a, **k: None)
    return tmp_path, archive


def test_the_first_download_holds_nothing_of_the_second_part(folder):
    path, archive = folder
    files = [u for u in archive.asked if u.endswith(".zip")]
    assert not [u for u in files if "TSLA" in u or "USDC" in u or "240628" in u] and not [u for u in files if u[-11:-7] == "2025" and u[-6:-4] > "01"]
    assert max(u[-14:-4] for u in files if "metrics" in u) == "2024-12-22" and min(u[-14:-4] for u in files if "metrics" in u) == "2021-12-05"
    p = script.panel(path, script.ENDS["first"])
    assert p.markets == ("AAUSDT", "BBUSDT", "DEADUSDT") and p.close.shape[0] == (date(2024, 12, 29) - script.BEGIN).days + 1
    assert np.isnan(p.open_interest[p.row(date(2023, 1, 1))]).all() and p.open_interest[p.row(date(2023, 1, 8)), 0] == 6
    early = p.row(date(2022, 5, 8))
    assert p.open_interest[early, 0] == 7 and np.isnan(p.large[early, 0]), "the open interest counts without the large traders"
    assert np.isnan(p.close[p.row(date(2022, 4, 1)):, 2]).all() and p.close[p.row(date(2022, 3, 31)), 2] == 2 + 31 % 3
    again = len(archive.asked)
    script.fetch(path, "first", say=lambda *a, **k: None)
    assert not [u for u in archive.asked[again:] if u.endswith(".zip")], "what is there is not asked again"


def test_the_second_download_changes_nothing_of_the_first_part(folder):
    path, archive = folder
    def first_part(part: str) -> str:
        p = script.panel(path, script.ENDS[part])
        return script.digest(p, script._weeks(p, test.FIRST))
    before = first_part("first")
    archive.views, asked = 9, len(archive.asked)                     # Wikimedia has counted the old years again
    script.fetch(path, "second", say=lambda *a, **k: None)
    p = script.panel(path, script.ENDS["second"])
    assert first_part("first") == first_part("second") == before and p.views[p.row(date(2024, 12, 29)), 0] == 5 and p.views[p.row(date(2024, 12, 30)), 0] == 9
    assert [u for u in archive.asked[asked:] if "metrics" in u and "2024-12-29" in u], "a forecast learns from the week between the parts too"
    assert not [u for u in archive.asked[asked:] if u.endswith("2024-12.zip")]


def test_each_part_once_in_order_and_with_the_same_data(folder, monkeypatch):
    path, _ = folder
    monkeypatch.setattr(test, "LEAST_COINS", {s: 2 for s in (*test.SIGNS, test.SHOWN_APART)})
    with pytest.raises(script.Stop, match="first part comes first"):
        script.second(path)
    got = script.first(path)
    assert got["commit"] == "c" * 40 and len(got["digest"]) == 64 and got["about"]["weeks"] == 208 and got["about"]["coins stopped in the week"] == 1
    with pytest.raises(script.Stop, match="calculated once"):
        script.first(path)
    with pytest.raises(script.Stop, match="last week is not there"):
        script.second(path)
    later = json.loads((path / "days/AAUSDT.json").read_text())
    for d in range(20_088, 20_815):                                  # 2025 and 2026
        later["candles"][str(d)] = [3, 1, 2, 30, 7]
    (path / "days/AAUSDT.json").write_text(json.dumps(later))
    (path / "days/NEWUSDT.json").write_text(json.dumps({"candles": {"20500": [1, 1, 1, 1, 1]}, "funding": {}, "done": []}))
    p = script.panel(path, script.ENDS["second"])
    assert "NEWUSDT" in p.markets and script.digest(p, script._weeks(p, test.FIRST)) == got["digest"], "a market that came later changes nothing"
    keep = later["candles"]["19000"]
    later["candles"]["19000"] = [3, 1, 2, 30, 8]
    (path / "days/AAUSDT.json").write_text(json.dumps(later))
    with pytest.raises(script.Stop, match="not what it was"):
        script.second(path)
    later["candles"]["19000"] = keep
    (path / "days/AAUSDT.json").write_text(json.dumps(later))
    assert script.second(path)["works"] == [] and "WORKS: nothing" in script.report(path)
    with pytest.raises(script.Stop, match="calculated once"):
        script.second(path)


def test_other_code_than_main_is_refused(monkeypatch):
    answers = {"diff": 1}

    class Git:
        stdout = ""

        def __init__(self, code):
            self.returncode = code
    monkeypatch.setattr(script.subprocess, "run", lambda args, **k: Git(answers.get(args[3], 0)))
    with pytest.raises(script.Stop, match="not that of main"):
        script.code_on_main()
    answers["diff"] = 0
    assert script.code_on_main() == ""


def test_the_report_tells_all_of_what_works(tmp_path):
    plain = {"weeks": 103, "mean": 0.05, "error": 0.01, "p": 0.001}
    more = plain | {"holm": 0.002, "top_tenth": 0.09, "error_with": 0.1, "error_without": 0.2, "forecast_weeks": 103, "works": True}
    (tmp_path / "second.json").write_text(json.dumps({"at": "now", "commit": "c" * 40, "digest": "d" * 64, "about": {}, "works": ["S1 wild"], "apart": {},
                                                      "all": {test.COUNTINGS[0]: {"S1 wild": plain, "S2 wild": plain}}, "seen": {test.COUNTINGS[0]: {"S1 wild": more}}}))
    text = script.report(tmp_path)
    assert "Holm 0.0020  top tenth +0.0900, error 0.10000 with it and 0.20000 without" in text and "S2 wild" in text and "WORKS: S1 wild" in text


def test_it_stops_at_what_was_agreed(tmp_path):
    (tmp_path / "received.json").write_text("900000001")
    with pytest.raises(script.Stop, match="more than was agreed"):
        script.Line(tmp_path).get("https://example.org")
