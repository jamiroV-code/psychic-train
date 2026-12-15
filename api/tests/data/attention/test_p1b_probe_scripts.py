"""WP0 step 8 tests for owner-only probe scripts p02_telegram_probe.py and p11_news_probe.py."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import httpx
import pytest

from api.tests.network_guard import deny_network
from api.tests.p1b_support import p1b_env  # noqa: F401

pytestmark = pytest.mark.usefixtures("p1b_env")

REPO_ROOT = Path(__file__).resolve().parents[4]
TASK_DIR = REPO_ROOT / "process" / "features" / "narrative-mindshare" / "active" / "narrative-zero-cost-pipeline_08-12-26"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "p1b"
P02_PATH = TASK_DIR / "p02_telegram_probe.py"
P11_PATH = TASK_DIR / "p11_news_probe.py"


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    deny_network(monkeypatch)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_probe_scripts_compile_and_define_main():
    for path, name in ((P02_PATH, "p02_mod"), (P11_PATH, "p11_mod")):
        src = path.read_text(encoding="utf-8")
        compile(src, str(path), "exec")
        mod = _load(path, name)
        assert callable(mod.main)


def test_probe_scripts_hold_no_secret_and_no_write_call():
    for path in (P02_PATH, P11_PATH):
        src = path.read_text(encoding="utf-8")
        assert "write_text(" not in src
        assert "write_bytes(" not in src
        assert 'open(' not in src or '"w"' not in src
        assert "Authorization" not in src


@pytest.mark.parametrize("status", [418, 429, 503], ids=["418", "429", "503"])
def test_probe_stops_at_the_first_418_429_or_5xx(status, capsys):
    p02 = _load(P02_PATH, f"p02_stop_{status}")
    calls: list[str] = []
    transport = httpx.MockTransport(lambda req: (calls.append(str(req.url)), httpx.Response(status, text="stop"))[1])
    with httpx.Client(transport=transport) as client:
        rc = p02.main(client=client, sleep=lambda _: None)
    assert rc == 2
    assert len(calls) == 1
    capsys.readouterr()

    p11 = _load(P11_PATH, f"p11_stop_{status}")
    calls2: list[str] = []
    t2 = httpx.MockTransport(lambda req: (calls2.append(str(req.url)), httpx.Response(status, text="stop"))[1])
    with httpx.Client(transport=t2) as client:
        rc2 = p11.main(client=client, sleep=lambda _: None, today=date(2026, 12, 15))
    assert rc2 == 2
    assert len(calls2) == 1
    capsys.readouterr()


def test_probe_stops_cleanly_on_a_200_with_a_wrong_body(capsys):
    p02 = _load(P02_PATH, "p02_bad")
    t1 = httpx.MockTransport(lambda req: httpx.Response(200, text="not html", headers={"content-type": "application/json"}))
    with httpx.Client(transport=t1) as client:
        assert p02.main(client=client, sleep=lambda _: None) == 2

    p11 = _load(P11_PATH, "p11_bad")
    t2 = httpx.MockTransport(lambda req: httpx.Response(200, text="<<<not xml>>>", headers={"content-type": "application/xml"}))
    with httpx.Client(transport=t2) as client:
        assert p11.main(client=client, sleep=lambda _: None, today=date(2026, 12, 15)) == 2
    capsys.readouterr()


def test_probe_output_never_holds_message_text_names_or_tokens(capsys):
    p02 = _load(P02_PATH, "p02_leak")
    html = (FIXTURES / "tg_page_newest.html").read_text(encoding="utf-8")

    def h_tg(req: httpx.Request) -> httpx.Response:
        if p02.NONEXISTENT_HANDLE in req.url.path:
            return httpx.Response(302, headers={"location": "https://t.me/none"})
        return httpx.Response(200, text=html, headers={"content-type": "text/html; charset=utf-8"})

    with httpx.Client(transport=httpx.MockTransport(h_tg)) as client:
        assert p02.main(client=client, sleep=lambda _: None) == 0
    out_tg = capsys.readouterr().out
    for sentinel in ("SENTINEL-TEXT", "SENTINEL-AUTHOR", "SENTINEL-URL"):
        assert sentinel not in out_tg

    p11 = _load(P11_PATH, "p11_leak")
    rss = (FIXTURES / "rss_basic.xml").read_text(encoding="utf-8")
    disc = (FIXTURES / "discourse_latest.json").read_text(encoding="utf-8")
    hn = (FIXTURES / "hn_window_a.json").read_text(encoding="utf-8")

    def h_news(req: httpx.Request) -> httpx.Response:
        if req.url.host == "hn.algolia.com":
            return httpx.Response(200, text=hn, headers={"content-type": "application/json"})
        if req.url.path.endswith("/latest.json"):
            return httpx.Response(200, text=disc, headers={"content-type": "application/json"})
        return httpx.Response(200, text=rss, headers={"content-type": "application/xml"})

    with httpx.Client(transport=httpx.MockTransport(h_news)) as client:
        assert p11.main(client=client, sleep=lambda _: None, today=date(2026, 12, 15)) == 0
    out_news = capsys.readouterr().out
    for sentinel in ("SENTINEL-TEXT", "SENTINEL-AUTHOR", "SENTINEL-URL"):
        assert sentinel not in out_news


def test_p02_never_follows_redirects(capsys):
    p02 = _load(P02_PATH, "p02_redir")
    seen_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen_urls.append(str(req.url))
        return httpx.Response(302, headers={"location": "https://t.me/redirected_target"})

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False) as client:
        rc = p02.main(client=client, sleep=lambda _: None)
    assert rc == 0
    assert all("redirected_target" not in u for u in seen_urls)
    capsys.readouterr()


def test_p11_prints_nbhits_against_len_hits_per_window_and_the_oldest_item_age_per_feed(capsys):
    p11 = _load(P11_PATH, "p11_fmt")
    rss = (FIXTURES / "rss_basic.xml").read_text(encoding="utf-8")
    disc = (FIXTURES / "discourse_latest.json").read_text(encoding="utf-8")
    hn = (FIXTURES / "hn_window_a.json").read_text(encoding="utf-8")

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "hn.algolia.com":
            return httpx.Response(200, text=hn, headers={"content-type": "application/json"})
        if req.url.path.endswith("/latest.json"):
            return httpx.Response(200, text=disc, headers={"content-type": "application/json"})
        return httpx.Response(200, text=rss, headers={"content-type": "application/xml"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert p11.main(client=client, sleep=lambda _: None, today=date(2026, 12, 15)) == 0
    out = capsys.readouterr().out
    assert "oldest_age_h=" in out
    assert "nbHits=1 len_hits=1" in out
