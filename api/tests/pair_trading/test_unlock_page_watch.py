"""Cited-page watcher (Phase 06 Stage 1, S1-E2; decision 18). Fake transport (httpx.MockTransport), fake clock."""
from __future__ import annotations

import gzip
import hashlib
import json
import logging

import httpx
import pytest

from api.data import cache
from api.data.pair_trading import unlock_page_watch as pw
from api.data.pair_trading.unlock_schedules import CitedUrl
from api.tests.pair_trading.cg_fakes import approve, client, set_pending

H = "docs.quartzine.test"
MARKER = "PLANTED-BODY-MARKER-7f3a"
VIS = "visible-text-v1"
HTML = {"Content-Type": "text/html; charset=utf-8"}


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


class Site:
    """Routes by (method, path); records (time, method, url, user-agent)."""

    def __init__(self, clock, routes, robots=(200, "")):
        self.clock, self.routes, self.robots, self.seen = clock, routes, robots, []

    def __call__(self, req: httpx.Request):
        self.seen.append((self.clock(), req.method, str(req.url), req.headers.get("user-agent")))
        if req.url.path == "/robots.txt":
            status, text = self.robots
            if status == "down":
                raise httpx.ConnectError("unreachable")
            return httpx.Response(status, text=text)
        r = self.routes.get((req.method, req.url.host + req.url.path)) or self.routes.get(
            ("*", req.url.host + req.url.path))
        if r is None:
            return httpx.Response(404, text="missing")
        return r() if callable(r) else r


def page(body=f"<html>{MARKER}</html>", etag='"v1"', status=200, **headers):
    h = {"ETag": etag, **headers} if etag else dict(headers)
    return httpx.Response(status, text=body, headers=h)


def urls(*paths, host=H, coin="quartzine-fixture"):
    return [CitedUrl(f"https://{host}{p}", host, coin, ("team-cliff",), True) for p in paths]


@pytest.fixture(autouse=True)
def _approved():
    approve("unlock-page-watch")


def check(site, us, clock, earlier=None, deadline=None):
    return pw.check_host(H, us, transport=client(site), clock=clock, sleep=clock.sleep, earlier=earlier or {},
                         approved_hosts={H}, deadline=deadline)


def by_url(records):
    return {r.url: r for r in records}


# --- robots --------------------------------------------------------------------------------------------------------

def test_robots_2xx_disallow_means_no_request():
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page()}, robots=(200, "User-agent: *\nDisallow: /a\n"))
    (r,) = check(site, urls("/a"), c)
    assert r.outcome == "robots-disallowed" and [s[2] for s in site.seen] == [f"https://{H}/robots.txt"]


@pytest.mark.parametrize("robots,outcome", [((404, ""), "fetched"), ((500, ""), "robots-disallowed"),
                                            (("down", ""), "robots-disallowed")])
def test_robots_status_classes(robots, outcome):
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page()}, robots=robots)
    (r,) = check(site, urls("/a"), c)
    assert r.outcome == outcome


@pytest.mark.parametrize("text,path,allowed", [
    ("User-agent: *\nDisallow: /docs\nAllow: /docs/tokenomics\n", "/docs/tokenomics", True),
    ("User-agent: *\nAllow: /docs/tokenomics\nDisallow: /docs\n", "/docs/other", False),
    ("User-agent: *\nDisallow: /docs/\nAllow: /docs/\n", "/docs/x", True),                  # Allow wins a tie
    ("User-agent: *\nDisallow: /\n\nUser-agent: JustOwling-Unlock-Watch\nAllow: /\n", "/x", True),
    ("User-agent: *\nAllow: /\n\nuser-agent: justowling-unlock-watch\ndisallow: /x\n", "/x", False),
    ("User-agent: *\nDisallow: /*.pdf$\n", "/a/b.pdf", False),
    ("User-agent: *\nDisallow: /*.pdf$\n", "/a/b.pdf?x=1", True),
    ("User-agent: other\nDisallow: /\n", "/x", True),
    ("User-agent: *\nDisallow:\n", "/x", True),
    ("# c\nUser-agent: *  # all\nDisallow: /p*q\n", "/pzzq/r", False),
])
def test_rfc9309_matching(text, path, allowed):
    assert pw.Robots.parse(text).allowed(path) is allowed


def test_robots_counts_toward_spacing_and_crawl_delay_is_honoured():
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page(), ("GET", H + "/b"): page()})
    check(site, urls("/a", "/b"), c)
    times = [s[0] for s in site.seen]
    assert len(times) == 3 and all(b - a >= 10 for a, b in zip(times, times[1:]))
    c2 = Clock()
    site2 = Site(c2, {("GET", H + "/a"): page()}, robots=(200, "User-agent: *\nCrawl-delay: 25\nAllow: /\n"))
    check(site2, urls("/a"), c2)
    assert site2.seen[1][0] - site2.seen[0][0] >= 25


# --- request flow --------------------------------------------------------------------------------------------------

def first(site_routes, *paths):
    c = Clock()
    site = Site(c, site_routes)
    return check(site, urls(*paths), c), site, c


def test_first_check_is_one_get_with_a_hash_and_the_body_is_never_kept(caplog):
    caplog.set_level(logging.DEBUG)
    (r,), site, _ = first({("GET", H + "/a"): page()}, "/a")
    assert [s[1] for s in site.seen] == ["GET", "GET"]
    body = f"<html>{MARKER}</html>".encode()
    assert r.outcome == "fetched" and r.sha256 == hashlib.sha256(body).hexdigest() and r.bytes == len(body)
    assert r.hash_kind == VIS                                       # text/plain: whitespace-collapsed text
    assert r.etag == '"v1"' and r.status == 200
    assert set(pw.record_doc(r)) == {"url", "host", "outcome", "status", "etag", "last_modified", "sha256",
                                     "bytes", "fetched_at", "hash_kind"}
    assert MARKER not in caplog.text and MARKER not in json.dumps(pw.record_doc(r))
    for p in cache.CACHE_ROOT.rglob("*"):
        if p.is_file():
            assert MARKER.encode() not in p.read_bytes()


def test_html_body_is_hashed_as_visible_text_and_never_kept(caplog):
    caplog.set_level(logging.DEBUG)
    body = f"<html><head><script>var k='{MARKER}';</script></head><body><p>Visible {MARKER}</p></body></html>"
    (r,), _, _ = first({("GET", H + "/a"): page(body=body, **HTML)}, "/a")
    assert r.hash_kind == VIS and r.sha256 == hashlib.sha256(f"Visible {MARKER}".encode()).hexdigest()
    assert r.bytes == len(body.encode())
    assert MARKER not in caplog.text and MARKER not in json.dumps(pw.record_doc(r))
    for p in cache.CACHE_ROOT.rglob("*"):
        if p.is_file():
            assert MARKER.encode() not in p.read_bytes()


A = ('<html><head><style>p{color:red}</style><script nonce="abc">var t=1;</script></head><body><!-- build 1 -->'
     '<p class="x">Block   reward\n is <b>8</b> TRX</p><noscript>enable js</noscript>'
     '<template><p>hidden</p></template></body></html>')
B = ('<html><head><style>p{color:blue}</style><script nonce="zzz">var t=2;</script></head><body><!-- build 2 -->'
     '<p class="y" data-id="9">Block reward is <b>8</b>  TRX</p><noscript>other</noscript>'
     '<template><p>gone</p></template></body></html>')


def test_visible_text_ignores_code_comments_attributes_and_whitespace():
    ha, ka = pw.fingerprint(A.encode(), "text/html; charset=utf-8")
    hb, kb = pw.fingerprint(B.encode(), "text/html")
    hc, _ = pw.fingerprint(A.replace("<b>8</b>", "<b>16</b>").encode(), "text/html")
    assert ka == kb == VIS and ha == hb != hc
    assert ha == hashlib.sha256(b"Block reward is 8 TRX").hexdigest()


@pytest.mark.parametrize("body,ctype,want,kind", [
    (b"a  b\n\tc ", "text/plain; charset=utf-8", b"a b c", VIS),
    (b'{"a":  1}', "application/json", b'{"a": 1}', VIS),
    (b"k =  1\n", "application/toml", b"k = 1", VIS),
    (b"<a>  x </a>", "application/xml", b"<a> x </a>", VIS),
    (b"\x00\x01  raw", "application/pdf", b"\x00\x01  raw", "raw-bytes"),
    (b"<p>x  y</p>", None, b"<p>x  y</p>", "raw-bytes"),
])
def test_text_types_collapse_whitespace_other_types_keep_raw_bytes(body, ctype, want, kind):
    assert pw.fingerprint(body, ctype) == (hashlib.sha256(want).hexdigest(), kind)


@pytest.mark.parametrize("body", [
    "<p>naïve 5 €</p>".encode("utf-8"),
    "<p>naïve  5 €</p>".encode("utf-8-sig"),                       # UTF-8 BOM
    "<p>naïve 5\n€</p>".encode("utf-16"),                          # UTF-16 BOM (platform byte order)
    b"\xfe\xff" + "<p>naïve 5 €</p>".encode("utf-16-be"),
])
def test_without_a_header_charset_utf8_and_boms_decode_to_visible_text(body):
    assert pw.fingerprint(body, "text/html") == (hashlib.sha256("naïve 5 €".encode()).hexdigest(), VIS)


def test_without_a_header_charset_a_non_utf8_body_falls_back_to_latin1_text():
    euro, pound = "<p>Price 5€</p>".encode("cp1252"), "<p>Price 5£</p>".encode("cp1252")
    he, ke = pw.fingerprint(euro, "text/html")
    hp, kp = pw.fingerprint(pound, "text/html")
    assert ke == kp == VIS and he != hp                            # distinct bytes stay distinct, kind unchanged
    assert he == hashlib.sha256(euro[3:-4].decode("latin-1").encode("utf-8")).hexdigest()
    assert pw.fingerprint(euro, "text/html; charset=windows-1252")[1] == VIS      # a named charset still decodes


def test_an_ascii_day_then_a_cp1252_day_is_a_content_change():
    ascii_body = "<p>Price 5 EUR</p>"
    hist = [pw.PageRecord(f"https://{H}/a", H, "fetched", 200, None, None,
                          pw.fingerprint(ascii_body.encode(), "text/html")[0], len(ascii_body),
                          "2026-11-27T12:00:00Z", VIS)]
    c = Clock()
    body = "<p>Price 5€</p>".encode("cp1252")
    site = Site(c, {("GET", H + "/a"): httpx.Response(200, content=body, headers={"Content-Type": "text/html"})})
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": hist})
    assert r.outcome == "changed" and r.hash_kind == VIS
    (item,) = pw.changes({r.url: hist}, [r])
    assert item.kind == "content-changed"


def test_every_request_carries_the_fixed_user_agent():
    _, site, _ = first({("GET", H + "/a"): page()}, "/a")
    assert {s[3] for s in site.seen} == {"justowling-unlock-watch/1.0"}


def test_gzip_and_plain_bodies_hash_equal():
    body = b"<html>same page</html>"
    (plain,), _, _ = first({("GET", H + "/a"): httpx.Response(200, content=body)}, "/a")
    (zipped,), _, _ = first({("GET", H + "/a"): httpx.Response(200, content=gzip.compress(body),
                                                               headers={"Content-Encoding": "gzip"})}, "/a")
    assert plain.sha256 == zipped.sha256 == hashlib.sha256(body).hexdigest()


def later(routes, prev):
    c = Clock()
    site = Site(c, routes)
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": [prev]})
    return r, site


def prev_record(etag='"v1"', body=f"<html>{MARKER}</html>", hash_kind=VIS):
    return pw.PageRecord(f"https://{H}/a", H, "fetched", 200, etag, None, hashlib.sha256(body.encode()).hexdigest(),
                         len(body), "2026-11-26T12:00:00Z", hash_kind)


def _set_manual(entries):
    """Set (or, with `None`, remove) the watch row's `manual_recheck` list in the test's copy of the registry."""
    import os
    p = os.environ["PAIR_TRADING_SOURCES_PATH"]
    doc = json.loads(open(p, encoding="utf-8").read())
    for r in doc["sources"]:
        if r["id"] == "unlock-page-watch":
            r.pop("manual_recheck", None)
            if entries is not None:
                r["manual_recheck"] = entries
    open(p, "w", encoding="utf-8").write(json.dumps(doc))


MANUAL = {"url": f"https://{H}/a", "reason": "visible text carries a live price", "decided_on": "2026-11-28",
          "record_ref": "plan#owner-2026-11-28"}


def test_manual_recheck_list_is_read_from_the_watch_row_and_validated():
    _set_manual(None)
    assert pw.manual_recheck() == {}
    _set_manual([])
    assert pw.manual_recheck() == {}
    _set_manual([MANUAL])
    assert pw.manual_recheck() == {f"https://{H}/a": MANUAL}
    for bad in ({**MANUAL, "reason": ""}, {**MANUAL, "decided_on": "28-11-2026"}, {**MANUAL, "url": "nope"},
                {**MANUAL, "record_ref": None}):
        _set_manual([bad])
        with pytest.raises(ValueError, match="manual_recheck"):
            pw.manual_recheck()


def test_a_manual_recheck_url_gets_no_request_and_other_urls_of_its_host_are_watched():
    rows = urls("/a", "/b")
    planned, skipped = pw.plan_rows(rows, {H}, manual={f"https://{H}/a": MANUAL})
    assert [u.url for u in planned] == [f"https://{H}/b"]
    (rec,) = skipped
    assert (rec.url, rec.outcome, rec.status, rec.sha256, rec.fetched_at) == (f"https://{H}/a", "manual-recheck",
                                                                             None, None, None)
    assert pw.changes({rec.url: [prev_record()]}, [rec]) == []


def test_after_the_listing_is_removed_the_next_check_is_a_baseline():
    url = f"https://{H}/a"
    hist = [pw.PageRecord(url, H, "manual-recheck", None, None, None, None, None, None),
            pw.PageRecord(url, H, "manual-recheck", None, None, None, None, None, None),
            prev_record(body="<html>weeks old</html>")]
    c = Clock()
    site = Site(c, {("HEAD", H + "/a"): page(body=""), ("GET", H + "/a"): page(body="today", etag=None)})
    (r,) = check(site, urls("/a"), c, earlier={url: hist})
    assert r.outcome == "fetched" and [s[1] for s in site.seen] == ["GET", "GET"]
    assert pw.changes({url: hist}, [r]) == []


def test_a_record_without_hash_kind_makes_the_next_check_a_baseline():
    old = prev_record(body="<html>other bytes</html>", hash_kind=None)
    r, site = later({("HEAD", H + "/a"): page(body=""), ("GET", H + "/a"): page(body="<p>now</p>", **HTML)}, old)
    assert [s[1] for s in site.seen] == ["GET", "GET"] and r.outcome == "fetched" and r.hash_kind == VIS
    assert pw.changes({r.url: [old]}, [r]) == []


@pytest.mark.parametrize("hashed_kind,outcome", [(VIS, "metadata-changed"), (None, "fetched")])
def test_status_only_records_are_skipped_when_choosing_the_comparison_record(hashed_kind, outcome):
    url = f"https://{H}/a"
    hashed = prev_record(hash_kind=hashed_kind)                     # same body as the GET below
    status_only = [pw.PageRecord(url, H, "deferred", None, None, None, None, None, None),
                   pw.PageRecord(url, H, "failed", None, None, None, None, None, "2026-11-27T12:00:00Z"),
                   pw.PageRecord(url, H, "unchanged", 200, '"v1"', None, None, None, "2026-11-27T13:00:00Z")]
    c = Clock()
    site = Site(c, {("HEAD", H + "/a"): page(body="", etag='"v2"'), ("GET", H + "/a"): page(etag='"v2"')})
    (r,) = check(site, urls("/a"), c, earlier={url: [*status_only, hashed]})
    assert r.outcome == outcome and r.hash_kind == VIS            # pre-switch hashed record: baseline
    assert pw.changes({url: [*status_only, hashed]}, [r]) == []


def test_a_different_hash_kind_makes_the_new_check_a_baseline():
    old = prev_record(body="<html>raw</html>", hash_kind="raw-bytes")
    r, _ = later({("HEAD", H + "/a"): page(body="", etag='"v2"'),
                  ("GET", H + "/a"): page(body="<p>new</p>", etag='"v2"', **HTML)}, old)
    assert r.outcome == "fetched" and r.hash_kind == VIS
    assert pw.changes({r.url: [old]}, [r]) == []


def _rec(outcome, sha, kind, day):
    return pw.PageRecord(f"https://{H}/a", H, outcome, 200, None, None, hashlib.sha256(sha.encode()).hexdigest(), 1,
                         f"2026-11-{day}T12:00:00Z", kind)


def test_the_baseline_after_a_hash_kind_switch_is_check_one_of_the_varies_rule():
    hist = [_rec("changed", "v3", VIS, 25), _rec("changed", "v2", VIS, 24), _rec("fetched", "v1", VIS, 23),
            _rec("changed", "old2", None, 22), _rec("fetched", "old1", None, 21)]
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page(body="v4", etag=None)})
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": hist})
    assert r.outcome == "content-varies-each-fetch"


def test_a_varies_record_from_before_the_switch_does_not_keep_validator_mode():
    hist = [_rec("content-varies-each-fetch", "old", None, 21)]
    c = Clock()
    site = Site(c, {("HEAD", H + "/a"): httpx.Response(200), ("GET", H + "/a"): page(body="v1", etag=None)})
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": hist})
    assert r.outcome == "fetched" and r.hash_kind == VIS and [s[1] for s in site.seen] == ["GET", "GET"]


def test_later_head_with_same_etag_makes_no_get():
    r, site = later({("HEAD", H + "/a"): page(body=""), ("GET", H + "/a"): page()}, prev_record())
    assert [s[1] for s in site.seen] == ["GET", "HEAD"] and r.outcome == "unchanged" and r.sha256 is None


def test_new_etag_same_hash_is_metadata_changed_and_raises_nothing():
    r, site = later({("HEAD", H + "/a"): page(body="", etag='"v2"'), ("GET", H + "/a"): page(etag='"v2"')},
                    prev_record())
    assert [s[1] for s in site.seen] == ["GET", "HEAD", "GET"] and r.outcome == "metadata-changed"
    assert pw.changes({r.url: [prev_record()]}, [r]) == []


def test_new_etag_new_hash_raises_a_review_item_naming_coins_and_events():
    r, _ = later({("HEAD", H + "/a"): page(body="", etag='"v2"'), ("GET", H + "/a"): page(body="new", etag='"v2"')},
                 prev_record())
    assert r.outcome == "changed"
    (item,) = pw.changes({r.url: [prev_record()]}, [r], citations={r.url: [("quartzine-fixture", ("team-cliff",))]})
    assert item.kind == "content-changed" and item.earlier["sha256"] == prev_record().sha256
    assert item.later["sha256"] == r.sha256 and item.citations == [("quartzine-fixture", ("team-cliff",))]


@pytest.mark.parametrize("head", [httpx.Response(405), httpx.Response(501), httpx.Response(200)])
def test_head_refused_or_without_validators_makes_one_get(head):
    r, site = later({("HEAD", H + "/a"): head, ("GET", H + "/a"): page()}, prev_record())
    assert [s[1] for s in site.seen] == ["GET", "HEAD", "GET"] and r.sha256 == prev_record().sha256


def _st(outcome, status, day):
    return pw.PageRecord(f"https://{H}/a", H, outcome, status, None, None, None, None, f"2026-11-{day}T12:00:00Z")


@pytest.mark.parametrize("hist,new,kind", [
    ([_st("refused", 429, 27), _st("fetched", 200, 26)], _st("unchanged", 200, 28), None),
    ([_st("fetched", 200, 26)], _st("http-status", 404, 28), "status-changed"),
    ([_st("refused", 429, 27), _st("http-status", 404, 26)], _st("fetched", 200, 28), "status-changed"),
    ([_st("fetched", 200, 26)], _st("refused", 503, 28), None),             # a refused day is no status change
    ([_st("skipped-host-refused", None, 27), _st("failed", None, 27), _st("deferred", None, 27),
      _st("refused", 403, 27), _st("fetched", 200, 26)], _st("unchanged", 200, 28), None),
])
def test_status_class_compares_completed_checks_only(hist, new, kind):
    items = pw.changes({new.url: hist}, [new])
    assert [i.kind for i in items] == ([kind] if kind else [])
    if kind:
        assert items[0].earlier["outcome"] != "refused"


def test_status_class_change_is_a_review_item():
    r, _ = later({("HEAD", H + "/a"): httpx.Response(404), ("GET", H + "/a"): httpx.Response(404, text="gone")},
                 prev_record())
    (item,) = pw.changes({r.url: [prev_record()]}, [r])
    assert item.kind == "status-changed" and r.status == 404


# --- refusals, pacing, caps ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("resp", [httpx.Response(403, headers={"cf-mitigated": "challenge"}), httpx.Response(429),
                                  httpx.Response(200, headers={"cf-mitigated": "challenge"})])
def test_refusal_stops_the_host_without_retry(resp):
    records, site, _ = first({("GET", H + "/a"): resp, ("GET", H + "/b"): page()}, "/a", "/b")
    got = by_url(records)
    assert got[f"https://{H}/a"].outcome == "refused"
    assert got[f"https://{H}/b"].outcome == "skipped-host-refused"
    assert [s[2] for s in site.seen].count(f"https://{H}/a") == 1 and f"https://{H}/b" not in [s[2] for s in site.seen]


def test_the_31st_url_is_deferred_oldest_checked_first():
    paths = [f"/p{i}" for i in range(31)]
    routes = {("GET", H + p): page() for p in paths}
    earlier = {f"https://{H}/p0": [prev_record()]}                           # p0 was checked before: goes last
    c = Clock()
    site = Site(c, {**routes, ("HEAD", H + "/p0"): page(body="")})
    records = by_url(check(site, urls(*paths), c, earlier=earlier))
    assert records[f"https://{H}/p0"].outcome == "deferred"
    assert sum(r.outcome == "deferred" for r in records.values()) == 1


def test_thirty_minute_stop_defers_the_rest():
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page(), ("GET", H + "/b"): page()})
    records = by_url(check(site, urls("/a", "/b"), c, deadline=15.0))
    assert records[f"https://{H}/a"].outcome == "fetched" and records[f"https://{H}/b"].outcome == "deferred"


# --- redirects and scope -------------------------------------------------------------------------------------------

def redirect(to):
    return httpx.Response(301, headers={"Location": to})


def test_redirect_off_host_is_not_followed():
    (r,), site, _ = first({("GET", H + "/a"): redirect("https://evil.test/x")}, "/a")
    assert r.outcome == "redirected-off-host" and not any("evil.test" in s[2] for s in site.seen)


def test_redirect_to_a_robots_disallowed_path_is_not_followed():
    c = Clock()
    site = Site(c, {("GET", H + "/a"): redirect(f"https://{H}/private/x"), ("GET", H + "/private/x"): page()},
                robots=(200, "User-agent: *\nDisallow: /private\n"))
    (r,) = check(site, urls("/a"), c)
    assert r.outcome == "redirected-off-host" and f"https://{H}/private/x" not in [s[2] for s in site.seen]


def test_redirect_inside_the_host_is_followed_and_a_sixth_stops():
    (r,), _, _ = first({("GET", H + "/a"): redirect("/b"), ("GET", H + "/b"): page()}, "/a")
    assert r.outcome == "fetched"
    chain = {("GET", H + f"/r{i}"): redirect(f"/r{i + 1}") for i in range(7)}
    (r,), site, _ = first(chain, "/r0")
    assert r.outcome == "too-many-redirects" and sum("/r" in s[2] and "robots" not in s[2] for s in site.seen) == 6


def test_too_large_body():
    big = httpx.Response(200, content=b"x" * (pw.MAX_BYTES + 1))
    (r,), _, _ = first({("GET", H + "/a"): big}, "/a")
    assert r.outcome == "too-large" and r.sha256 is None


def test_plan_skips_hosts_outside_the_row_and_non_effective_entries(tmp_path):
    from api.data.pair_trading import unlock_schedules as us
    cs = us.CuratedSet(root=tmp_path, folder_exists=True, coins={})
    rows = [CitedUrl(f"https://{H}/a", H, "c1", ("e",), True), CitedUrl("https://other.test/b", "other.test", "c1",
                                                                        ("e",), True),
            CitedUrl(f"https://{H}/c", H, "c2", ("e",), False)]
    planned, skipped = pw.plan_rows(rows, {H})
    assert [u.url for u in planned] == [f"https://{H}/a"]
    assert {r.url for r in skipped} == {"https://other.test/b", f"https://{H}/c"}
    assert {r.outcome for r in skipped} == {"host-not-approved"}
    assert pw.plan(cs, {H}) == []


def test_a_non_approved_host_gets_no_request():
    c = Clock()
    site = Site(c, {})
    records = pw.check_host("other.test", urls("/a", host="other.test"), transport=client(site), clock=c,
                            sleep=c.sleep, earlier={}, approved_hosts={H})
    assert site.seen == [] and {r.outcome for r in records} == {"host-not-approved"}


def test_pending_source_gets_no_client(monkeypatch):
    set_pending("unlock-page-watch")
    built = []
    monkeypatch.setattr(pw, "_new_client", lambda: built.append(1))
    records = pw.check_host(H, urls("/a"), clock=Clock(), earlier={}, approved_hosts={H})
    assert built == [] and {r.outcome for r in records} == {"source-not-approved"}


def test_content_varies_each_fetch_after_three_changed_checks():
    hist = []
    for i in range(3):
        rec = pw.PageRecord(f"https://{H}/a", H, "fetched" if i == 0 else "changed", 200, None, None,
                            hashlib.sha256(str(i).encode()).hexdigest(), 1, f"2026-11-2{i}T12:00:00Z", VIS)
        hist.insert(0, rec)
    c = Clock()
    site = Site(c, {("HEAD", H + "/a"): httpx.Response(200), ("GET", H + "/a"): page(body="fresh", etag=None)})
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": hist})
    assert r.outcome == "content-varies-each-fetch"
    (item,) = pw.changes({r.url: hist}, [r])
    assert item.kind == "content-varies-each-fetch"
    c2 = Clock()                                                    # from then on: validators only, none here
    site2 = Site(c2, {("HEAD", H + "/a"): httpx.Response(200)})
    (r2,) = check(site2, urls("/a"), c2, earlier={f"https://{H}/a": [r, *hist]})
    assert r2.outcome == "not-watchable" and [s[1] for s in site2.seen] == ["GET", "HEAD"]
    assert pw.changes({r.url: [r, *hist]}, [r2]) == []


def _varies_history(etag):
    url = f"https://{H}/a"
    varies = pw.PageRecord(url, H, "content-varies-each-fetch", 200, etag, None, "f" * 64, 1, "2026-11-20T12:00:00Z",
                           VIS)
    unchanged = pw.PageRecord(url, H, "unchanged", 200, etag, None, None, None, "2026-11-21T12:00:00Z")
    deferred = pw.PageRecord(url, H, "deferred", None, None, None, None, None, None)
    return [deferred, unchanged, varies]                            # newest first: a skipped day on top


def test_validator_mode_compares_with_the_newest_record_that_has_validators():
    hist = _varies_history('"X"')
    c = Clock()
    site = Site(c, {("HEAD", H + "/a"): httpx.Response(200, headers={"ETag": '"X"'})})
    (r,) = check(site, urls("/a"), c, earlier={f"https://{H}/a": hist})
    assert r.outcome == "unchanged"
    assert pw.changes({r.url: hist}, [r]) == []
    c2 = Clock()
    site2 = Site(c2, {("HEAD", H + "/a"): httpx.Response(200, headers={"ETag": '"Y"'})})
    (r2,) = check(site2, urls("/a"), c2, earlier={f"https://{H}/a": hist})
    assert r2.outcome == "validators-changed"
    (item,) = pw.changes({r2.url: hist}, [r2])
    assert item.earlier["etag"] == '"X"' and item.later["etag"] == '"Y"'


def test_one_pacer_per_host_for_the_whole_run():
    b = "www.quartzine.test"
    c = Clock()
    site = Site(c, {("GET", H + "/a"): page(status=302, Location=f"https://{b}/x"),
                    ("GET", b + "/x"): page(), ("GET", b + "/y"): page()})
    pacers = pw.Pacers()
    hosts = {H, b}
    pw.check_host(H, urls("/a"), transport=client(site), clock=c, sleep=c.sleep, approved_hosts=hosts,
                  pacers=pacers)
    pw.check_host(b, urls("/y", host=b), transport=client(site), clock=c, sleep=c.sleep, approved_hosts=hosts,
                  pacers=pacers)
    for host in (H, b):
        times = [s[0] for s in site.seen if f"//{host}/" in s[2]]
        assert len(times) >= 2 and all(y - x >= pw.MIN_GAP_S for x, y in zip(times, times[1:])), (host, times)
