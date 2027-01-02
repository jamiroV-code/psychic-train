"""The program's own prices only grow, and a price or size is one that the exchange takes."""
from __future__ import annotations

from decimal import Decimal

import pytest

from api.execution.candles import Candles, CandlesBroken, Difference
from api.execution.columns import DAY, HOUR, columns
from api.execution.ticks import ceil_price, cut_size, floor_price, part_of, text

D0 = 20_000 * DAY


def day(k: int, close: float = 10.0):
    return (D0 + k * DAY, close * 1.1, close * 0.9, close, 5.0)


def test_days_are_kept_and_a_hole_stays_a_hole(tmp_path):
    c = Candles(tmp_path / "candles")
    assert c.add("SOL", "day", [day(0), day(1), day(3), day(4)], seen_ms=D0 + 4 * DAY + HOUR) == []             # day 4 is not over
    for store in (c, Candles(tmp_path / "candles")):
        rows = store.last("SOL", "day", D0 + 4 * DAY + HOUR, 5)
        assert columns(rows, "day")["close"] == [None, 10.0, 10.0, None, 10.0] and columns(rows, "day")["volume"][1] == 5.0
        assert store.last("NEW", "hour", D0, 2) == [None, None]


def test_the_first_version_counts_and_another_one_is_told(tmp_path):
    c, seen = Candles(tmp_path), D0 + 9 * DAY
    c.add("SOL", "day", [day(0)], seen_ms=seen)
    size = (tmp_path / "c_SOL.jsonl").stat().st_size
    assert c.add("SOL", "day", [day(0)], seen_ms=seen) == [] and (tmp_path / "c_SOL.jsonl").stat().st_size == size
    [told] = c.add("SOL", "day", [day(0, 12.0)], seen_ms=seen)
    assert told == Difference("SOL", "day", D0, day(0)[1:], day(0, 12.0)[1:])
    again = Candles(tmp_path)
    assert again.last("SOL", "day", D0 + DAY, 1) == [day(0)[1:]] and again.add("SOL", "day", [day(0, 12.0)], seen_ms=seen) == []


def test_a_program_that_died_while_writing(tmp_path):
    c = Candles(tmp_path)
    c.add("SOL", "day", [day(0), day(1)], seen_ms=D0 + 9 * DAY)
    path = tmp_path / "c_SOL.jsonl"
    path.write_bytes(path.read_bytes()[:-20])
    c, before = Candles(tmp_path), path.read_bytes()
    assert c.last("SOL", "day", D0 + 2 * DAY, 2) == [day(0)[1:], None] and path.read_bytes() == before                     # reading changes nothing
    c.add("SOL", "day", [day(1)], seen_ms=D0 + 9 * DAY)
    assert Candles(tmp_path).last("SOL", "day", D0 + 2 * DAY, 2) == [day(0)[1:], day(1)[1:]]
    path.write_bytes(b"nonsense\n" + path.read_bytes())
    with pytest.raises(CandlesBroken):
        Candles(tmp_path).last("SOL", "day", D0, 1)


def test_all_rows_or_none(tmp_path, monkeypatch):
    c = Candles(tmp_path)
    with pytest.raises(ValueError):
        c.add("SOL", "day", [day(0), (D0 + 1, 11.0, 9.0, 10.0, 5.0)], seen_ms=D0 + 9 * DAY)
    with monkeypatch.context() as m, pytest.raises(OSError):
        m.setattr("api.execution.candles.os.fsync", lambda _: (_ for _ in ()).throw(OSError("full")))
        c.add("SOL", "day", [day(1)], seen_ms=D0 + 9 * DAY)
    assert c.last("SOL", "day", D0 + 2 * DAY, 2) == [None, None]
    c.add("SOL", "day", [day(0)], seen_ms=D0 + 9 * DAY)
    assert Candles(tmp_path).last("SOL", "day", D0 + DAY, 1) == [day(0)[1:]]


def test_names_that_windows_does_not_know_apart(tmp_path):
    c = Candles(tmp_path)
    for k, name in enumerate(("CON", "btc", "BTC", "kPEPE", "KPEPE", "BTC-spot")):
        c.add(name, "day", [day(0, 10.0 + k)], seen_ms=D0 + DAY)
    assert [Candles(tmp_path).last(n, "day", D0 + DAY, 1)[0][2] for n in ("CON", "btc", "BTC", "kPEPE", "KPEPE", "BTC-spot")] == [10.0, 11.0, 12.0, 13.0, 14.0, 15.0]
    assert len({p.name.lower() for p in tmp_path.iterdir()}) == 6


@pytest.mark.parametrize("line", ['["day",true,2.0,1.0,1.5,5.0,9]', '["day",1,2.0,1.0,1.5,5.0,99999999999]', '["day",0,2.0,1.0,NaN,5.0,99999999999]', '["day",0,2.0,1.0,1.5,5.0,"x"]', '["day",0,2.0,1.0,1.5,5.0,9]', '["week",0,1.0,99999999999]'])
def test_a_line_that_cannot_be_right(tmp_path, line):
    (tmp_path / "c_SOL.jsonl").write_text(line + "\n")
    with pytest.raises(CandlesBroken):
        Candles(tmp_path).last("SOL", "day", D0, 1)


@pytest.mark.parametrize(("coin", "row"), [("../x", day(0)), ("SOL", (D0 + 1, 11.0, 9.0, 10.0, 5.0)), ("SOL", (D0, 9.0, 9.5, 10.0, 5.0)), ("SOL", (D0, 11.0, 0.0, 10.0, 5.0)), ("SOL", (D0, 11.0, 9.0, float("nan"), 5.0)),
                                           ("SOL", (D0, 11.0, 9.0, 10.0))])
def test_what_cannot_be_right_is_refused(tmp_path, coin, row):
    with pytest.raises(ValueError):
        Candles(tmp_path).add(coin, "day", [row], seen_ms=D0 + 9 * DAY)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(("x", "size_decimals", "low", "high"), [
    (100_001.0, 5, "100001", "100001"), (100_001.5, 5, "100001", "100002"), (12_345.6, 5, "12345", "12346"), (1_234.56, 2, "1234.5", "1234.6"), (0.0123456, 0, "0.012345", "0.012346"),
    (0.000123456, 0, "0.000123", "0.000124"), (1.23456, 4, "1.23", "1.24"), (99_999.5, 5, "99999", "100000"), (7.0, 2, "7", "7")])
def test_a_price_on_a_step(x, size_decimals, low, high):
    """At most five figures and 6 places less those of the size; a whole price is always good."""
    assert (text(floor_price(x, size_decimals)), text(ceil_price(x, size_decimals))) == (low, high)


def test_spot_has_more_places_and_a_size_is_cut_off():
    assert text(floor_price(0.000123456, 0, "spot")) == "0.00012345"
    assert [text(cut_size(x, 2)) for x in (1.239, -1.239, 0.009, 5.0)] == ["1.23", "1.23", "0", "5"] and cut_size(0.1 + 0.2, 1) == Decimal("0.3")
    assert [text(part_of(x, 5.0, 2)) for x in (1.231, -1.23, 4.999, 5.0, 7.0)] == ["1.24", "1.23", "5", "5", "5"]
    assert [text(cut_size(0.3 - 0.1, 1)), text(part_of(0.7 - 1.0, 1.0, 1))] == ["0.2", "0.3"] and text(cut_size(1.99996, 0)) == "1" and text(cut_size(0.00417 - 0.0020800004, 5)) == "0.00208"                              # the noise of a subtraction is no step
    with pytest.raises(ValueError):
        floor_price(0.0, 2)
