---
slug: screener-equities-comparison-ccxt-offline
date: 2026-11-27
verdict: VIABLE
originating-phase: innovate
---

# Offline CCXT XYZ/five-interval feasibility

## Hypothesis
Installed ccxt 4.5.78 can explicitly discover XYZ HIP-3 markets with fetchMarkets.hip3.dexes=['xyz'], retain the parsed market's raw baseName, and construct/parse candleSnapshot requests for 15m, 1h, 4h, 1d and 1w without cash-session filtering.

## Mechanism Under Test
The installed synchronous Python Hyperliquid implementation, not a replacement exchange or forwarding-only double: load_markets → fetch_currencies/fetch_markets → fetch_hip3_markets → parse_markets/parse_market/set_markets; then fetch_ohlcv → generated publicPostInfo → request signing/JSON serialization → stubbed Exchange.fetch HTTP boundary → parse_ohlcvs/parse_ohlcv.

Only the decoded HTTP response boundary is stubbed. Fixtures contain provider-shaped metadata and numeric strings, never normalized markets or OHLCV arrays. Real ccxt produces the normalized symbol, collateral mapping, asset offset, serialized requests, numeric conversion and chronological sorting. Request assertions inspect the actual signed URL, HTTP method, headers and JSON body. The fixtures deliberately arrive newest-first.

Fixture instrument: xyz:NVDA. This is a synthetic response for that identifier, NOT evidence that NVDA or any other XYZ market is currently listed or active. The metadata's activity, prices, dex ordering and resulting market ID are fixture values.

## Probe Family
1 — Local process / Node-or-Python runtime script (Python subprocess invoked through Eval's shell helper).

## Probe Cost Class
cheap-local. Safety gate met: offline-only permission was explicit; no network/provider permission was granted or used. A Python audit hook rejects every socket.* audit event before importing ccxt. A deliberate getaddrinfo call is intercepted before DNS. The original ccxt Exchange.fetch is replaced with a fail-closed function; each isolated exchange then receives the in-memory response stub. No provider socket or DNS lookup executes.

The first attempt completed all library discovery/request/parse operations but exited 1 because its final guard accounting incorrectly required no attempted socket creation at all. urllib3 checks local IPv6 capability during import; the guard blocked that socket construction. The completed invocation below preserves the same blocking policy, records its stack, and permits only that already-blocked _has_ipv6 capability attempt in the final accounting. No network restriction was relaxed. The completed invocation exited 0.

## Probe Method
Runtime discovery used glob on api/.venv/Scripts/python* and api/.venv/Lib/site-packages/ccxt/hyperliquid.py, rather than assuming an interpreter installation. The discovered executable was run with -B and stdin, leaving no probe script or bytecode scaffolding. No application module, singleton, cache, watchlist, layout or service was invoked. Source references were read only. No repository tests, build, lint or formatter ran.

Two otherwise equivalent real exchange instances use default market types (spot/swap/hip3). The negative control keeps dexes=[]; the explicit case changes only dexes=['xyz'] (rate limiting is disabled in both local instances). The fixture perpDexs list puts xyz tenth, after nine decoys, to distinguish explicit selection from the default range(1,10) scan. Empty native spot/core-swap metadata keeps the probe focused. XYZ metadata supplies collateralToken=0 and spotMeta supplies token 0=USDC, exercising the library's real collateral-name resolution rather than injecting market properties.

The fixture clock is fixed at 2026-11-27T12:07:00Z. Calls use since=2026-11-15T00:00:00Z and limit=5000. Each interval receives one historical and one current/forming fixture. The intraday historical row is Saturday 2026-11-21T12:00:00Z; daily history includes Saturday 2026-11-21T00:00:00Z. Weekly rows start Monday 2026-11-16 and Monday 2026-11-23, with the latter still forming at the fixed clock. A separate deliberately unaligned weekly-parser control uses Saturday's timestamp; it tests absence of calendar validation, NOT a valid provider weekly boundary.

Exact completed invocation, from the work root:

```bash
api/.venv/Scripts/python.exe -B - <<'PY'
import sys
import traceback

blocked = []
def audit(event, args):
    if event.startswith('socket.'):
        blocked.append({'event': event, 'frames': [{'file': f.filename.replace(chr(92), '/').rsplit('/', 1)[-1], 'function': f.name, 'line': f.lineno} for f in traceback.extract_stack(limit=6)[:-1]]})
        raise RuntimeError('OFFLINE_GUARD: ' + event)
sys.addaudithook(audit)

import socket
try:
    socket.getaddrinfo('offline-guard.invalid', 443)
except RuntimeError as exc:
    print('guard_self_check=' + str(exc))
else:
    raise AssertionError('DNS guard did not intercept')
blocked.clear()

import copy
import json
from datetime import datetime, timezone
import ccxt
from ccxt.base.exchange import Exchange

def forbidden_fetch(*args, **kwargs):
    raise AssertionError('Unstubbed ccxt transport is forbidden')
Exchange.fetch = forbidden_fetch

def ms(iso):
    return int(datetime.fromisoformat(iso.replace('Z', '+00:00')).timestamp() * 1000)
def emit(name, data):
    print(name + '=' + json.dumps(data, separators=(',', ':')))

now = ms('2026-11-27T12:07:00Z')
since = ms('2026-11-15T00:00:00Z')
starts = {
    '15m': ['2026-11-21T12:00:00Z', '2026-11-27T12:00:00Z'],
    '1h': ['2026-11-21T12:00:00Z', '2026-11-27T12:00:00Z'],
    '4h': ['2026-11-21T12:00:00Z', '2026-11-27T12:00:00Z'],
    '1d': ['2026-11-21T00:00:00Z', '2026-11-27T00:00:00Z'],
    '1w': ['2026-11-16T00:00:00Z', '2026-11-23T00:00:00Z'],
}
durations = {'15m': 900000, '1h': 3600000, '4h': 14400000, '1d': 86400000, '1w': 604800000}
values = [
    {'o': '101.25', 'h': '105.5', 'l': '99.75', 'c': '104.125', 'v': '12.5'},
    {'o': '104.125', 'h': '108.75', 'l': '103.5', 'c': '107.25', 'v': '3.75'},
]
fixtures = {}
for tf, timestamps in starts.items():
    rows = []
    for i, iso in enumerate(timestamps):
        t = ms(iso)
        rows.append(dict(values[i], t=t, T=t + durations[tf] - 1, s='xyz:NVDA', i=tf, n=7))
    fixtures[tf] = list(reversed(rows))

dexes = [None] + [{'name': 'decoy' + str(i)} for i in range(1, 10)] + [{'name': 'xyz'}]
spot_meta = {'tokens': [{'name': 'USDC', 'index': 0, 'weiDecimals': 8, 'szDecimals': 8}], 'universe': []}
xyz_meta = [
    {'collateralToken': 0, 'universe': [{'name': 'xyz:NVDA', 'szDecimals': 3, 'maxLeverage': 20, 'isDelisted': False}]},
    [{'markPx': '107.25'}],
]

def make_exchange(explicit):
    config = {'enableRateLimit': False}
    if explicit:
        config['options'] = {'fetchMarkets': {'hip3': {'dexes': ['xyz']}}}
    ex = ccxt.hyperliquid(config)
    ex.milliseconds = lambda: now
    captured = []
    def transport(url, method='GET', headers=None, body=None):
        assert url == 'https://api.hyperliquid.xyz/info'
        assert method == 'POST' and headers == {'Content-Type': 'application/json'}
        payload = json.loads(body)
        captured.append({'url': url, 'method': method, 'headers': headers, 'body': payload})
        kind = payload['type']
        if kind == 'spotMeta':
            response = spot_meta
        elif kind == 'spotMetaAndAssetCtxs':
            response = [spot_meta, []]
        elif kind == 'perpDexs':
            response = dexes
        elif kind == 'metaAndAssetCtxs':
            response = xyz_meta if payload.get('dex') == 'xyz' else [{'universe': []}, []]
        elif kind == 'candleSnapshot':
            assert payload['req']['coin'] == 'xyz:NVDA'
            response = fixtures[payload['req']['interval']]
        else:
            raise AssertionError('Unexpected request: ' + str(payload))
        return copy.deepcopy(response)
    ex.fetch = transport
    return ex, captured

emit('runtime', {'version': ccxt.__version__, 'module': ccxt.__file__, 'python': sys.executable})
default, default_calls = make_exchange(False)
default.load_markets()
emit('default_control', {'fetchMarkets': default.options['fetchMarkets'], 'requests': [c['body'] for c in default_calls], 'symbols': default.symbols})
ex, calls = make_exchange(True)
ex.load_markets()
emit('explicit_discovery', {'fetchMarkets': ex.options['fetchMarkets'], 'requests': [c['body'] for c in calls], 'cachedCurrenciesById': ex.options['cachedCurrenciesById']})
market = next(iter(ex.markets.values()))
emit('parsed_market', {key: market[key] for key in ['symbol', 'id', 'base', 'baseName', 'quote', 'settle', 'swap', 'active']})
for tf in starts:
    before = len(calls)
    result = ex.fetch_ohlcv(market['symbol'], tf, since=since, limit=5000)
    assert len(calls) == before + 1
    emit('candles_' + tf, {'request': calls[-1], 'input_start_order': [r['t'] for r in fixtures[tf]], 'parsed': result, 'retained_current_fixture': result[-1][0] == ms(starts[tf][-1])})
weekend = copy.deepcopy(fixtures['1d'][-1])
weekend['i'] = '1w'
emit('weekly_parser_weekend_control', {'raw': weekend, 'parsed': ex.parse_ohlcv(weekend, market), 'note': 'deliberately unaligned weekly timestamp; parser has no calendar validation'})
expected_old = 'XYZ-NVDA/USDC:USDC'
emit('resolver_lookup', {'existing_market_symbol_key': expected_old, 'exact_key_present': expected_old in ex.markets, 'actual_key': market['symbol'], 'bare_NVDA_matches_base_or_baseName': any(m['base'] == 'NVDA' or m['baseName'] == 'NVDA' for m in ex.markets.values())})
assert all(item['event'] == 'socket.__new__' and any(frame['function'] == '_has_ipv6' for frame in item['frames']) for item in blocked), blocked
emit('network_guard', {'blocked_attempts_after_self_check': blocked, 'fixture_http_calls': len(default_calls) + len(calls), 'network_calls_made': 0})
PY
```

## Evidence Captured
Observed completed-process output (exit 0):

```text
guard_self_check=OFFLINE_GUARD: socket.getaddrinfo
runtime={"version":"4.5.78","module":"C:\\Users\\jamir\\documents\\my_site\\api\\.venv\\Lib\\site-packages\\ccxt\\__init__.py","python":"C:\\Users\\jamir\\documents\\my_site\\api\\.venv\\Scripts\\python.exe"}
default_control={"fetchMarkets":{"types":["spot","swap","hip3"],"hip3":{"limit":10,"dexes":[]}},"requests":[{"type":"spotMeta"},{"type":"spotMetaAndAssetCtxs"},{"type":"metaAndAssetCtxs"},{"type":"perpDexs"},{"type":"metaAndAssetCtxs","dex":"decoy1"},{"type":"metaAndAssetCtxs","dex":"decoy2"},{"type":"metaAndAssetCtxs","dex":"decoy3"},{"type":"metaAndAssetCtxs","dex":"decoy4"},{"type":"metaAndAssetCtxs","dex":"decoy5"},{"type":"metaAndAssetCtxs","dex":"decoy6"},{"type":"metaAndAssetCtxs","dex":"decoy7"},{"type":"metaAndAssetCtxs","dex":"decoy8"},{"type":"metaAndAssetCtxs","dex":"decoy9"}],"symbols":[]}
explicit_discovery={"fetchMarkets":{"types":["spot","swap","hip3"],"hip3":{"limit":10,"dexes":["xyz"]}},"requests":[{"type":"spotMeta"},{"type":"spotMetaAndAssetCtxs"},{"type":"metaAndAssetCtxs"},{"type":"perpDexs"},{"type":"metaAndAssetCtxs","dex":"xyz"}],"cachedCurrenciesById":{"0":"USDC"}}
parsed_market={"symbol":"XYZ-NVDA/USDC:USDC","id":"200000","base":"XYZ-NVDA","baseName":"xyz:NVDA","quote":"USDC","settle":"USDC","swap":true,"active":true}
candles_15m={"request":{"url":"https://api.hyperliquid.xyz/info","method":"POST","headers":{"Content-Type":"application/json"},"body":{"type":"candleSnapshot","req":{"coin":"xyz:NVDA","interval":"15m","startTime":1794700800000,"endTime":1795781220000}}},"input_start_order":[1795780800000,1795262400000],"parsed":[[1795262400000,101.25,105.5,99.75,104.125,12.5],[1795780800000,104.125,108.75,103.5,107.25,3.75]],"retained_current_fixture":true}
candles_1h={"request":{"url":"https://api.hyperliquid.xyz/info","method":"POST","headers":{"Content-Type":"application/json"},"body":{"type":"candleSnapshot","req":{"coin":"xyz:NVDA","interval":"1h","startTime":1794700800000,"endTime":1795781220000}}},"input_start_order":[1795780800000,1795262400000],"parsed":[[1795262400000,101.25,105.5,99.75,104.125,12.5],[1795780800000,104.125,108.75,103.5,107.25,3.75]],"retained_current_fixture":true}
candles_4h={"request":{"url":"https://api.hyperliquid.xyz/info","method":"POST","headers":{"Content-Type":"application/json"},"body":{"type":"candleSnapshot","req":{"coin":"xyz:NVDA","interval":"4h","startTime":1794700800000,"endTime":1795781220000}}},"input_start_order":[1795780800000,1795262400000],"parsed":[[1795262400000,101.25,105.5,99.75,104.125,12.5],[1795780800000,104.125,108.75,103.5,107.25,3.75]],"retained_current_fixture":true}
candles_1d={"request":{"url":"https://api.hyperliquid.xyz/info","method":"POST","headers":{"Content-Type":"application/json"},"body":{"type":"candleSnapshot","req":{"coin":"xyz:NVDA","interval":"1d","startTime":1794700800000,"endTime":1795781220000}}},"input_start_order":[1795737600000,1795219200000],"parsed":[[1795219200000,101.25,105.5,99.75,104.125,12.5],[1795737600000,104.125,108.75,103.5,107.25,3.75]],"retained_current_fixture":true}
candles_1w={"request":{"url":"https://api.hyperliquid.xyz/info","method":"POST","headers":{"Content-Type":"application/json"},"body":{"type":"candleSnapshot","req":{"coin":"xyz:NVDA","interval":"1w","startTime":1794700800000,"endTime":1795781220000}}},"input_start_order":[1795392000000,1794787200000],"parsed":[[1794787200000,101.25,105.5,99.75,104.125,12.5],[1795392000000,104.125,108.75,103.5,107.25,3.75]],"retained_current_fixture":true}
weekly_parser_weekend_control={"raw":{"o":"101.25","h":"105.5","l":"99.75","c":"104.125","v":"12.5","t":1795219200000,"T":1795305599999,"s":"xyz:NVDA","i":"1w","n":7},"parsed":[1795219200000,101.25,105.5,99.75,104.125,12.5],"note":"deliberately unaligned weekly timestamp; parser has no calendar validation"}
resolver_lookup={"existing_market_symbol_key":"XYZ-NVDA/USDC:USDC","exact_key_present":true,"actual_key":"XYZ-NVDA/USDC:USDC","bare_NVDA_matches_base_or_baseName":false}
network_guard={"blocked_attempts_after_self_check":[{"event":"socket.__new__","frames":[{"file":"<frozen importlib._bootstrap_external>","function":"exec_module","line":999},{"file":"<frozen importlib._bootstrap>","function":"_call_with_frames_removed","line":488},{"file":"connection.py","function":"<module>","line":137},{"file":"connection.py","function":"_has_ipv6","line":126},{"file":"socket.py","function":"__init__","line":233}]}],"fixture_http_calls":23,"network_calls_made":0}

```

### Interpretation and existing adapter constraints
- Explicit discovery requested only xyz's HIP-3 metadata despite xyz occupying fixture position ten. The default control requested decoy1 through decoy9 and never requested xyz. Its empty symbols list describes this fixture only, not live availability.
- Parsed symbol: **XYZ-NVDA/USDC:USDC**; base: **XYZ-NVDA**; baseName: **xyz:NVDA**; quote/settle: **USDC**. ID **200000** derives from the synthetic dex position and is not a live asset ID.
- Every interval produced a candleSnapshot body with coin=xyz:NVDA, the exact requested interval, startTime=1794700800000 and endTime=1795781220000. limit=5000 constrains ccxt parsing; it is not a serialized request field.
- Numeric strings were converted to numbers, timestamp t (not closing timestamp T) was retained, reverse-ordered input was sorted, and every current fixture survived. The historical OHLCV values were [101.25,105.5,99.75,104.125,12.5]; current values were [104.125,108.75,103.5,107.25,3.75]. Saturday bars survived the real fetch/parse path for intraday/daily. Weekly parsing retained the forming Monday-start bar, and direct parsing also accepted the deliberately noncanonical Saturday timestamp: ccxt does not enforce cash sessions or validate weekly alignment here.
- **No naming mismatch with equities_fallback.market_symbol for this fixture.** The existing DEPLOYER='XYZ' lookup constructs XYZ-NVDA/USDC:USDC, which is exactly the library-generated key and was observed present. Do not change that key to xyz:NVDA/USDC:USDC or send XYZ-NVDA as the provider coin. The raw request coin comes from baseName=xyz:NVDA.
- The generic ccxt_adapter.resolve_market_symbol does have a bare-ticker limitation: NVDA matches neither base=XYZ-NVDA nor baseName=xyz:NVDA. Its observed market-field comparison was false. An equity integration must use an appropriate discovered equity-market resolver, not assume generic bare-ticker resolution works. Existing resolver conclusions combine the actual ccxt market output with the read-only source at api/data/ccxt_adapter.py:319-355 and api/data/equities_fallback.py:24-44; these application functions/modules were not imported or invoked.
- Read-only api/data/ccxt_adapter.py:205-227 constructs ccxt.hyperliquid() with no options before load_markets(). **Its configuration needs an explicit xyz discovery choice before market loading if the design requires deterministic XYZ coverage.** Default first-nine discovery is insufficient. This licenses a design requirement, not editing the shared singleton in this probe. Explicit selection still calls perpDexs to compute offsets; it does not eliminate that dependency.
- Read-only api/data/equities_fallback.py:51-79 currently fetches only 1d, removes non-NYSE-session days, and derives 1w. That application path is not evidence for unfiltered native five-interval support and cannot be described as already satisfying the new source behavior. No application change was made.
- The sole non-self-check socket event was socket.__new__ from urllib3.util.connection._has_ipv6, blocked before socket creation. Both runs kept the network guard enabled. The completed run captured 23 in-memory HTTP-boundary invocations: 13 default-discovery, 5 explicit-discovery, 5 candles.

## Verdict
**VIABLE — strictly for the installed synchronous ccxt 4.5.78 local mechanism with provider-shaped fixtures.** Explicit XYZ discovery, normalization/baseName retention, five serialized interval requests, real OHLCV parsing and absence of cash-session filtering were empirically exercised. This does not establish live data or end-to-end application feasibility.

## Resulting Design Constraint
- **What this licenses:** INNOVATE may select a synchronous CCXT-based source mechanism that explicitly includes xyz before loading markets, resolves a market from discovered metadata, preserves its raw baseName for requests, and requests/parses native 15m/1h/4h/1d/1w without a library-imposed cash-session filter. The existing uppercase XYZ equity lookup matches this USDC-collateral fixture; provider requests must use the parsed raw coin identifier. Weekend/current-bar retention is licensed only as parser behavior demonstrated by fixtures.
- **What this forbids:** Treating default first-nine-dex scanning as deterministic XYZ discovery; assuming bare NVDA resolves through the generic resolver; claiming this probe verifies current XYZ listings, active markets, live candles or live interval support; relabelling fixtures as provider observations; assuming cash-session-filtered daily/derived-weekly application code already implements the desired pipeline. No source, dependency, lockfile, config, cache, user-data or SPEC edit is licensed by this artifact. No live/provider call or other higher-cost probe is authorized.
- **What remains uncertain (known-gap):** Current actual XYZ listings and collateral, live dex order and offsets, provider reachability/response shapes, actual returned candles for all five intervals, live history depth/gaps, live weekly anchoring and updates/forming-candle semantics, rate limits, and production application/source-selection/cache/refresh/UI behavior are **UNVERIFIED**. The fixture clock is not a live freshness observation. Async CCXT was not exercised. A separate read-only live-provider probe requires explicit double opt-in before any live call; until then, treat actual listing/candle availability as an open risk rather than a confirmed acceptance criterion.
