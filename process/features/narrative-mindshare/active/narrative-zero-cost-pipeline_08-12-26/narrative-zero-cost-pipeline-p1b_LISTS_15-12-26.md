# Zero-cost narrative pipeline P1b: seed lists and response shapes

- **Status:** draft r1, 15-12-26. The owner approves these lists once, as one Telegram batch card per list (PLAN-P1b WP5). Until then nothing here is collected.
- **How it was made:** every entry was checked with one real request from the cloud (honest User-Agent, at least 2 s apart). Only structure, counts, dates and ids were recorded. No message text, title or username is stored here.
- **List rule (design decision, 15-12-26):** the Telegram voice list holds independent voices only: news desks, research, analysts, on-chain analytics, community and trader commentary. Official project channels (for example toncoin, bnbchain, arbitrum, seinetwork) and exchange announcement channels are not independent voices, because a project always mentions its own coin and exchange listings fire together. They are moved to the "Excluded by rule" table in r2. Exchange listings are already captured by `tradeable_markets`.
- **r2 pending:** a second pass grows the Telegram list toward 45 independent channels and the newsletters toward 25.


Probed 2026-12-15 (UTC) with the honest UA, 2 s spacing. Niches are assigned from channel/outlet identity and handles; message content was not read or stored. Request totals: see shapes.md. Telegram ppd = (messages-1)/span of the 20-message first page, so it is a 1-day-or-less estimate for busy channels.

## Telegram (27 kept; target 40 to 50 NOT reached, see Coverage notes)

| handle | niche | preview ok | msgs on page 1 | newest (UTC) | est posts/day | views | reactions | note |
|---|---|---|---|---|---|---|---|---|
| wublockchainenglish | asia-english-desk | yes | 20 | 2026-12-15T02:33:26Z | 6.7 | yes (20/20) | no (0/20) | Wu Blockchain; identity inferred from handle, content not reviewed; oldest on page 2026-12-12T06:50:45Z |
| cointelegraph | general-news | yes | 14 | 2026-12-15T01:41:57Z | 19.9 | yes (14/14) | yes (14/14) | general-news; wire. Also in RSS list (same outlet, cross-source overlap); oldest on page 2026-12-14T10:02:24Z |
| watcherguru | general-news | yes | 17 | 2026-12-15T02:14:00Z | 28.9 | yes (17/17) | yes (17/17) | general-news; high volume headline wire; oldest on page 2026-12-14T12:57:08Z |
| the_block_crypto | general-news | yes | 20 | 2026-12-15T00:01:32Z | 6.0 | yes (20/20) | yes (16/20) | general-news; identity of handle (official The Block?) NOT verified; oldest on page 2026-12-11T20:17:19Z |
| onecryptofeed | general-news | yes | 20 | 2026-12-15T00:08:44Z | 46.3 | yes (20/20) | yes (3/20) | general-news; aggregator, 20 msgs cover well under 1 day; oldest on page 2026-12-14T14:17:12Z |
| cryptodifferlite | general-news | yes | 20 | 2026-12-15T02:34:59Z | 14.9 | yes (20/20) | no (0/20) | general-news; aggregator, 20 msgs cover under 1 day; oldest on page 2026-12-13T19:58:57Z |
| glassnode | onchain-analytics | yes | 17 | 2026-12-14T21:00:39Z | 4.1 | yes (17/17) | yes (17/17) | ; oldest on page 2026-12-10T23:00:46Z |
| cryptoquant_official | onchain-analytics | yes | 15 | 2026-12-14T08:21:26Z | 1.0 | yes (15/15) | yes (15/15) | ; oldest on page 2026-11-30T10:39:05Z |
| cryptoquant_alert | onchain-analytics | yes | 20 | 2026-12-15T02:10:13Z | 4.7 | yes (20/20) | yes (20/20) | alert-style, may be templated; check for price-tick-only content before approval; oldest on page 2026-12-11T01:20:33Z |
| drops_analytics | onchain-whale-flows | yes | 20 | 2026-12-14T22:38:27Z | 3.5 | yes (20/20) | yes (20/20) | alerts style; content not reviewed; oldest on page 2026-12-09T11:45:11Z |
| arbitrum | l2-ecosystem | yes | 20 | 2026-12-14T19:06:50Z | 3.7 | yes (20/20) | no (0/20) | ; oldest on page 2026-12-09T15:38:58Z |
| toncoin | l1-ton | yes | 19 | 2026-12-09T18:23:32Z | 0.1 | yes (17/19) | yes (17/19) | low volume; oldest on page 2026-04-08T17:07:54Z |
| bnbchain | l1-bnb | yes | 18 | 2026-12-09T13:04:59Z | 0.2 | yes (18/18) | yes (18/18) | low volume; oldest on page 2026-09-01T12:01:56Z |
| seinetwork | l1-sei | yes | 20 | 2026-12-14T14:24:22Z | 0.5 | yes (20/20) | yes (20/20) | ; oldest on page 2026-11-03T15:49:33Z |
| hyperliquid_announcements | derivatives-dex | yes | 20 | 2026-12-08T03:49:45Z | 0.2 | yes (20/20) | yes (20/20) | low volume (announcements); oldest on page 2026-09-18T06:46:01Z |
| bybit_announcements | exchange-listings-derivatives | yes | 20 | 2026-12-14T22:00:01Z | 3.5 | yes (20/20) | yes (20/20) | ; oldest on page 2026-12-09T13:30:01Z |
| binance_announcements | exchange-listings | yes | 20 | 2026-12-14T05:01:45Z | 3.9 | yes (20/20) | yes (20/20) | ; oldest on page 2026-12-09T07:01:42Z |
| bitget_announcements | exchange-listings | yes | 20 | 2026-12-14T16:26:09Z | 5.9 | yes (20/20) | yes (20/20) | ; oldest on page 2026-12-11T10:35:41Z |
| kucoin_news | exchange-listings | yes | 20 | 2026-12-14T15:32:59Z | 13.3 | yes (20/20) | yes (20/20) | high volume exchange notices; oldest on page 2026-12-13T05:21:48Z |
| upbit_news | exchange-listings-korea | yes | 20 | 2026-12-15T02:23:23Z | 3.8 | yes (20/20) | no (0/20) | Korean market listings; English posts assumed, not checked; oldest on page 2026-12-10T01:53:17Z |
| defimillion | defi-signals | yes | 20 | 2026-12-11T06:14:59Z | 1.5 | yes (20/20) | yes (13/20) | near-duplicate of icospeaksnews (same newest timestamp); signal-adjacent, vet before approval; oldest on page 2026-11-28T09:42:30Z |
| alpha_feed | defi-airdrop-education | yes | 20 | 2026-12-09T16:16:24Z | 0.2 | yes (11/20) | yes (10/20) | promotional, low volume (0.2/day); vet before approval; oldest on page 2026-08-19T17:11:01Z |
| airdropdetective | airdrop-launch-tracker | yes | 20 | 2026-12-12T13:00:12Z | 0.3 | yes (20/20) | no (0/20) | ; oldest on page 2026-10-13T15:00:19Z |
| cryptofuse3 | aggregator-airdrop-news | yes | 20 | 2026-12-15T01:07:50Z | 37.9 | yes (20/20) | yes (19/20) | possible near-duplicate of crypto_fdnew (rejected); high volume; oldest on page 2026-12-14T13:06:49Z |
| cryptodep | project-news-partnerships | yes | 20 | 2026-12-14T19:05:00Z | 3.2 | yes (20/20) | no (0/20) | niche inferred from search snippet title, not reviewed; oldest on page 2026-12-08T18:31:14Z |
| web3key_eng | web3-news | yes | 18 | 2026-12-14T13:21:57Z | 0.2 | yes (18/18) | no (0/18) | low volume; niche inferred from handle; oldest on page 2026-09-16T17:41:48Z |
| eightblocks | research-news | yes | 10 | 2026-12-11T17:21:11Z | 0.3 | yes (10/10) | yes (10/10) | preview shows only 10 msgs on page 1; niche not verified; oldest on page 2026-11-11T15:16:47Z |

## News RSS (15 kept; target 12 to 15)

| id | outlet | feed URL | format | items | newest | content-type | doctype | KB | note |
|---|---|---|---|---|---|---|---|---|---|
| news-coindesk | CoinDesk | https://www.coindesk.com/arc/outboundfeeds/rss/ | RSS2 | 25 | 2026-12-14 | application/xml | no | 28.4 |  |
| news-cointelegraph | Cointelegraph | https://cointelegraph.com/rss | RSS2 | 30 | 2026-12-15 | application/xml; charset=utf-8 | no | 51.4 |  |
| news-decrypt | Decrypt | https://decrypt.co/feed | RSS2 | 38 | 2026-12-14 | application/xml | no | 42.3 |  |
| news-theblock | The Block | https://www.theblock.co/rss.xml | RSS2 | 20 | 2026-12-14 | text/xml; charset=UTF-8 | no | 31.1 |  |
| news-cryptoslate | CryptoSlate | https://cryptoslate.com/feed/ | RSS2 | 10 | 2026-12-15 | application/rss+xml; charset=UTF-8 | no | 16.3 |  |
| news-beincrypto | BeInCrypto | https://beincrypto.com/feed/ | RSS2 | 12 | 2026-12-15 | application/rss+xml; charset=UTF-8 | no | 84.2 |  |
| news-thedefiant | The Defiant | https://thedefiant.io/api/feed | RSS2 | 100 | 2026-12-16 | application/rss+xml; charset=utf-8 | no | 137.4 | newest pubDate is a scheduled future date (2026-12-16); latest already-published item 2026-12-15; 100 items |
| news-dlnews | DL News | https://www.dlnews.com/arc/outboundfeeds/rss/ | RSS2 | 40 | 2026-12-01 | application/xml; charset=utf-8 | no | 267.2 | slow: newest 2026-12-01 (14 days), 267 KB |
| news-cryptobriefing | Crypto Briefing | https://cryptobriefing.com/feed/ | RSS2 | 30 | 2026-12-15 | application/rss+xml; charset=UTF-8 | no | 32.2 |  |
| news-bitcoinist | Bitcoinist | https://bitcoinist.com/feed/ | RSS2 | 8 | 2026-12-14 | application/rss+xml; charset=UTF-8 | no | 136.8 |  |
| news-protos | Protos | https://protos.com/feed/ | RSS2 | 10 | 2026-12-14 | application/rss+xml; charset=UTF-8 | no | 96.8 |  |
| news-unchained | Unchained | https://unchainedcrypto.com/feed/ | RSS2 | 10 | 2026-12-14 | application/rss+xml; charset=UTF-8 | no | 101.3 |  |
| news-blockworks | Blockworks | https://blockworks.com/feed | Atom | 50 | 2026-12-15 | text/xml | no | 54.7 | Atom; original /feed 308 to blockworks.com/feed; no namespaces |
| news-bitcoinmagazine | Bitcoin Magazine | https://bitcoinmagazine.com/feed | RSS2 | 10 | 2026-12-14 | application/rss+xml; charset=UTF-8 | no | 85.3 | original /.rss/full/ 301 to /feed |
| news-utoday | U.Today | https://u.today/rss.php | RSS2 | 94 | 2026-12-15 | application/rss+xml; charset=utf-8 | no | 55.7 | first try on /rss 301; final URL /rss.php; 94 items |

## Newsletters (10 kept; target 25 to 40 NOT reached; voice = outlet; limit 45 days)

| id | outlet | feed URL | format | items | newest | content-type | doctype | KB | note |
|---|---|---|---|---|---|---|---|---|---|
| nl-bankless | Bankless | https://www.bankless.com/rss/feed | RSS2 | 100 | 2026-12-14 | text/xml;charset=UTF-8 | no | 80.7 | 100 items; the feed is bankless.com/rss/feed |
| nl-cryptohayes | Crypto Hayes (Substack) | https://cryptohayes.substack.com/feed | RSS2 | 20 | 2026-12-14 | application/xml; charset=utf-8 | no | 1247.5 | 1.2 MB body, exceeds a small size cap; full content:encoded |
| nl-vitalik | Vitalik Buterin blog | https://vitalik.eth.limo/feed.xml | RSS2 | 180 | 2026-12-07 | text/xml; charset=utf-8 | no | 51.0 | single-author blog, newest 2026-12-07, 180 items; thin coin coverage |
| nl-bitcoinops | Bitcoin Optech | https://bitcoinops.org/feed.xml | Atom | 10 | 2026-12-14 | application/xml | no | 573.3 | Atom, 573 KB; dev/protocol focus, Bitcoin-centric |
| nl-coinmetrics | Coin Metrics State of the Network (Substack) | https://coinmetrics.substack.com/feed | RSS2 | 20 | 2026-12-10 | application/xml; charset=utf-8 | no | 1032.8 | 1.0 MB body |
| nl-chainalysis | Chainalysis blog | https://www.chainalysis.com/blog/feed/ | RSS2 | 10 | 2026-12-14 | application/rss+xml; charset=UTF-8 | no | 14.2 | vendor blog, 14 KB |
| nl-delphi | Delphi Digital (Substack) | https://delphidigital.substack.com/feed | RSS2 | 20 | 2026-12-09 | application/xml; charset=utf-8 | no | 2038.1 | 2.0 MB body; needs a size cap above 2 MB or a skip |
| nl-glassnode | Glassnode Insights | https://research.glassnode.com/rss/ | RSS2 | 15 | 2026-12-14 | application/rss+xml; charset=utf-8 | no | 258.4 | original URL 301 to research.glassnode.com/rss/ |
| nl-lido | Lido blog | https://blog.lido.fi/rss/ | RSS2 | 15 | 2026-12-11 | application/rss+xml; charset=utf-8 | no | 185.1 | Ghost; newest 2026-12-11 |
| nl-ethblog | Ethereum Foundation blog | https://blog.ethereum.org/en/feed.xml | RSS2 | 653 | 2026-12-09 | application/xml | no | 526.9 | 653 items, 527 KB; no namespaces; protocol-only |

## Discourse forums (15 kept; target 12 to 15)

| id | forum host | coin/protocol | topics | newest last_posted_at | users array | note |
|---|---|---|---|---|---|---|
| uniswap | gov.uniswap.org | Uniswap (UNI) | 30 | 2026-12-13T13:11:41Z | yes (70) |  |
| aave | governance.aave.com | Aave (AAVE) | 30 | 2026-12-14T21:03:04Z | yes (27) |  |
| arbitrum | forum.arbitrum.foundation | Arbitrum (ARB) | 30 | 2026-12-08T19:23:57Z | yes (49) |  |
| optimism | gov.optimism.io | Optimism (OP) | 30 | 2026-12-15T02:33:50Z | yes (51) |  |
| compound | www.comp.xyz | Compound (COMP) | 30 | 2026-12-14T17:00:34Z | yes (39) |  |
| lido | research.lido.fi | Lido (LDO) | 30 | 2026-12-14T19:39:57Z | yes (58) |  |
| sky | forum.skyeco.com | Sky/Maker (SKY, MKR) | 30 | 2026-12-15T00:45:49Z | yes (46) | original host redirected (301); host shown is the final one |
| ens | discuss.ens.domains | ENS | 30 | 2026-12-14T19:01:16Z | yes (43) |  |
| gnosis | forum.gnosis.io | Gnosis (GNO) | 30 | 2026-12-14T15:22:38Z | yes (60) |  |
| polygon | forum.polygon.technology | Polygon (POL) | 30 | 2026-12-09T08:08:10Z | yes (14) |  |
| dydx | dydx.forum | dYdX (DYDX) | 30 | 2026-12-15T01:00:42Z | yes (29) |  |
| balancer | forum.balancer.fi | Balancer (BAL) | 30 | 2026-12-12T17:28:23Z | yes (32) |  |
| starknet | community.starknet.io | Starknet (STRK) | 30 | 2026-12-14T15:27:11Z | yes (51) |  |
| celo | forum.celo.org | Celo (CELO) | 30 | 2026-12-14T22:31:31Z | yes (57) |  |
| 1inch | gov.1inch.network | 1inch (1INCH) | 30 | 2026-12-14T23:06:47Z | yes (28) | original host redirected (301); host shown is the final one |

## Rejected

| candidate | reason |
|---|---|
| tg:aave | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:airdropalert | stale: newest post 2025-04-25 (598 days) |
| tg:airdropsio | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:ambcrypto | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:aptos_announcements | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:arkhamintelligence | stale: newest post 2026-10-20 (56 days) |
| tg:avalancheavax | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bankless | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:base_chain | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:beincrypto | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:berachain | stale: newest post 2025-11-19 (390 days) |
| tg:binanceexchange | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bingx_official | 200 but 1 message on page; stale/placeholder (newest 2025-06-09T20:36:16Z) |
| tg:bitcoinmagazine | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bitcoinmagazine_news | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bitcoinsistemi | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bitfinex | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bitgetglobal | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:blockbeats_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:bybitenglish | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:cardano | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:celestia | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:chainlink | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:chainlinkofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coin_bureau | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coinbaseofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coindesk | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coinex_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coingecko | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coinglass | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coinglass_official | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:coinjournal | fresh (2026-12-14) but would be a 6th general news wire; reserve |
| tg:coinmarketcap_announcements | stale: newest post 2022-06-14 (1645 days) |
| tg:coinpedia | stale: newest post 2026-11-18 (26 days) |
| tg:cosmosproject | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:crypto_fdnew | near-duplicate of cryptofuse3 (37.6 vs 37.9 posts/day, newest 8 s apart); airdrop-quiz style |
| tg:cryptoinsiderslive | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:cryptonews_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:cryptopanic | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:cryptorank_io | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:cryptorank_news | stale: newest post 2024-10-25 (780 days) |
| tg:cryptoslate | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:curvefinance | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:dailyhodl | 200 but 1 message on page; stale/placeholder (newest 2024-02-04T15:36:17Z) |
| tg:dappradar | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:decryptmedia | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:defillama | stale: newest post 2026-11-22 (23 days) |
| tg:defiyield | stale: newest post 2021-09-26 (1906 days) |
| tg:delphi_digital | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:deribit | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:dexscreener | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:dextoolstracker | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:dropstab | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:dropstab_news | stale: newest post 2021-05-31 (2023 days) |
| tg:dydx | stale: newest post 2024-07-29 (869 days) |
| tg:dydxprotocol | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:eigenlayer | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:ens_domains | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:ethena_labs | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:ethereum_daily | stale: newest post 2026-09-08 (98 days) |
| tg:ethereumfoundation | 200 but 1 message on page; stale/placeholder (newest 2016-08-14T11:35:41Z) |
| tg:foresightnews_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:gateio_news | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:gmx_io | stale: newest post 2026-11-17 (27 days) |
| tg:gnosischain | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:icoanalytics | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:icospeaksnews | near-duplicate of defimillion (same newest timestamp to the second); fresh 2026-12-11 |
| tg:injectiveprotocol | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:jupiterexchange | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:kraken | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:krakenfx | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:l2beat | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:layer3xyz | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:layerzero_official | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:lidofinance | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:lookonchain | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:makerdao | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:messaricrypto | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:mexc_announcements | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:morpho_labs | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:nansen_ai | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:near_protocol | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:odailyofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:okx_announcements | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:okx_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:optimismfnd | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:panewslab | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:pendle_fi | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:phemex_official | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:polkadotofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:polygonofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:pump_fun | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:santimentfeed | stale: newest post 2022-11-26 (1479 days) |
| tg:scroll_zkp | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:solana | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:solanafloor | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:starknet | stale: newest post 2025-11-27 (382 days) |
| tg:suinetwork | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:suinetwork_official | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:synthetix_io | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:theblockcrypto | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:thedefiant | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:thedefireport | stale: newest post 2026-03-18 (272 days) |
| tg:thorchain | stale: newest post 2026-11-30 (15 days) |
| tg:tokenpost_en | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:tokenterminal | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:tonblockchain | stale: newest post 2024-06-01 (927 days) |
| tg:tondev_news | stale: newest post 2026-06-15 (182 days) |
| tg:tree_of_alpha | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:uniswapofficial | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:whale_alert | stale (2020) tick bot style |
| tg:wormholecrypto | 302 redirect to the t.me profile: handle missing, wrong, or preview disabled (indistinguishable) |
| tg:zksync | stale: newest post 2024-06-11 (917 days) |
| feed:nl-a16zcrypto | HTTP 301 |
| feed:nl-a16zfrontier | HTTP 301 |
| feed:nl-blockworksresearch | HTTP 000; no response in 15 s |
| feed:nl-chainlinkblog | HTTP 301 |
| feed:nl-coinbasebase | HTTP 403 |
| feed:nl-dailygwei | stale: newest 2022-10-12 (1525 days) |
| feed:nl-defiignas | stale: newest 2022-01-18 (1792 days) |
| feed:nl-dragonfly | stale: newest 2025-03-11 (644 days) |
| feed:nl-galaxy | HTTP 301 |
| feed:nl-kaiko | HTTP 301 |
| feed:nl-lynalden | HTTP 403 |
| feed:nl-messari | stale: newest 2019-12-03 (2568 days) |
| feed:nl-milkroad | HTTP 404 |
| feed:nl-opcollective | HTTP 403 |
| feed:nl-paradigm | HTTP 404 |
| feed:nl-rekt | HTTP 500 |
| feed:nl-solana | HTTP 429 (rate limit) |
| feed:nl-thedefireport | stale: newest 2024-06-06 (921 days) |
| feed:nl-tokenterminal | stale: newest 2023-01-30 (1414 days) |
| feed:nl-uniswapblog | HTTP 404 |
| feed:nl-web3isgoinggreat | HTTP 308 |
| feed:nl-weekinethereum | HTTP 000; no response in 15 s |
| discourse:curve (gov.curve.finance) | 403 on /latest.json after following a 301 from gov.curve.fi |

## Coverage notes

Shortfall: Telegram kept 27 of the 40 to 50 target and newsletters kept 10 of 25 to 40. Search surfaced almost no verified handles/feeds, guessed handles mostly 302 (hit rate about 25 percent), and the 220-request budget was spent (see shapes.md). More candidates should be added in a second pass before the owner approves; the structure below shows the intended spread.
Telegram niche spread: general-news 5 (cap), on-chain analytics 3, whale/flow 1, L1/L2 ecosystems 4 (arbitrum, ton, bnb, sei), derivatives/exchanges 6 (hyperliquid, bybit, binance, bitget, kucoin, upbit), DeFi signals/airdrop trackers 3-4, Asia-English 1 (Wu Blockchain; upbit_news Korea), misc project news 3. Missing: governance digests, developer/infra news, research desks, memecoin/new-listing watchers (dexscreener, pump.fun handles failed with 302).
Near-duplicate pairs: defimillion + icospeaksnews (identical newest second) and crypto_fdnew + cryptofuse3 (same rate, 8 s apart); one of each kept/rejected as listed. Cross-source overlap: cointelegraph is both a Telegram channel and an RSS outlet; binance/bybit/kucoin/upbit/bitget announcements are listing notices that all fire on the same coin on the same day (correlated, not independent).
Telegram first page is 20 messages: for aggregators at 15-46 posts/day that is under one UTC day, so backfill past yesterday 00:00 UTC needs `?before=` paging. Low-volume channels (0.1-0.3/day) will mostly yield a 0 for a day.
Newsletters are mostly publisher blogs, protocol-heavy (Optech, EF blog, Vitalik). Dead or stale (2019 to 2025): Messari, Token Terminal, The DeFi Report, Ignas, Daily Gwei, Dragonfly. Several feeds are very large (up to 2 MB), so the parser size cap must be decided (suggest 3 MB or per-feed override).
Discourse: 15 kept (13 on the first try plus sky and 1inch after following a 301; curve 403 after redirect, rejected). All return `users` and `more_topics_url`.

## Response shapes (structure only, for fixtures)

Observed 2026-12-15 UTC. Sources: 3 Telegram pages batches (about 140 channels probed, 52 returned a page with widgets), 25 feeds, 18 Discourse hosts, 3 Algolia calls. No message text, titles or usernames are recorded here.

### 1. Telegram `https://t.me/s/<handle>`

Status behaviour
- Existing channel, preview on: HTTP 200, HTML page, about 20 messages (observed 1 to 20; 20 is the page size), oldest first, newest last. Size about 22 KB (stub) to several hundred KB.
- Missing channel, wrong handle, OR channel with preview disabled: HTTP 302 with `location: https://t.me/<handle>`, zero-length body, `set-cookie: stel_ssid=...`. These cases are not distinguishable from each other by this request; the collector must treat a 302 as "gone or disabled" and report it. Of 140 probed handles 87 were 302. Do not follow the redirect (the target is the web profile page, not the preview).
- A 200 with 1 message means a nearly empty or old channel (seen for channels whose only post is years old). The collector should require msg count and a recent datetime, not only 200.
- Page 1 holds at most 20 messages: busy channels (15 to 46 posts/day) cover under one day per page.

Element map (class names observed on every kept page)
- Message wrapper: `div.tgme_widget_message_wrap.js-widget_message_wrap` containing `div.tgme_widget_message.js-widget_message[data-post="<handle>/<id>"][data-view="<opaque base64>"]`. The id is the integer after the slash in `data-post`. The handle in `data-post` keeps the channel's canonical case and can differ from the requested handle (one requested handle returned posts whose `data-post` carried a different handle, so verify the prefix).
- Datetime: `span.tgme_widget_message_meta > a.tgme_widget_message_date[href="https://t.me/<handle>/<id>"] > time.time[datetime="2026-12-14T10:02:24+00:00"]`, always ISO with `+00:00` offset; the element text is local-looking `HH:MM` and must not be used.
- Views: `span.tgme_widget_message_views` text, followed by `<span class="copyonly"> views</span>`. Formats seen (digits masked): `9`, `99`, `999`, `9.99K`, `9.9K`, `99K`, `999K`, `99.9K`, `9K`, `9.99M`. Absent on some messages (814 of 847 messages have it), so views are optional.
- Reactions: `div.tgme_widget_message_reactions.js-message_reactions` containing one `span.tgme_reaction` per emoji: `<span class="tgme_reaction"><i class="emoji" style="background-image:url(...)"><b>EMOJI</b></i>COUNT</span>`. COUNT is plain digits or `9.9K` / `9.99K` text. Paid-star reactions use `class="tgme_reaction tgme_reaction_paid"` with a text count. Present on 457 of 847 messages; absent entirely on some channels (for example the Wu Blockchain page showed none).
- Text: `div.tgme_widget_message_text.js-message_text` (absent on photo-only posts; 842 of 847 messages have it). Link preview: `a.tgme_widget_message_link_preview` with `.link_preview_site_name`, `.link_preview_title`, `.link_preview_description`.
- Author/header: `div.tgme_widget_message_author > a.tgme_widget_message_owner_name`. Info block: `div.tgme_widget_message_info`.
- Forwarded: `div.tgme_widget_message_forwarded_from` with `a.tgme_widget_message_forwarded_from_name` (34 occurrences in 847 messages). The collector can skip these so syndicated channels do not double count.
- Reply: `a.tgme_widget_message_reply` (3 occurrences). Media: `tgme_widget_message_photo_wrap`, `tgme_widget_message_video_player`, `message_media_not_supported_wrap` (unsupported media placeholder), polls `tgme_widget_message_poll*`, grouped media `tgme_widget_message_grouped_wrap`, inline buttons `tgme_widget_message_inline_keyboard`.
- Service message: the message div carries the extra class `service_message` (`div.tgme_widget_message.service_message`) and the body uses `tgme_widget_service_strong_text` / `tgme_widget_message_service_photo`. These still have `data-post` and `time[datetime]` and should be skipped for text matching (but are valid for the id cursor). A pinned-message marker was not seen as a distinct class in 847 messages; pins appear only as service text, which I did not verify.
- Older page: `div.tgme_widget_message_centered.js-messages_more_wrap > a.tme_messages_more.js-messages_more[href="/s/<handle>?before=<id>"][data-before="<id>"]` appears at the TOP of the message list; the id equals the oldest message id on the page. Also `<link rel="prev" href="/s/<handle>?before=<id>">` and `<link rel="canonical" href="/s/<handle>?before=<newest+N>">` in the head (canonical is not the plain URL, so do not use it for identity). The link is absent when the page already shows the first message (stub pages).
- Channel header: `div.tgme_channel_info`, `div.tgme_channel_info_header_title` (channel title element; the text was not recorded).

Minimal synthetic fixture (two messages, placeholder text only)

```html
<!DOCTYPE html>
<html><head>
<meta property="og:title" content="CHANNEL TITLE">
<link rel="canonical" href="/s/examplechan?before=1003">
<link rel="prev" href="/s/examplechan?before=1001">
</head><body>
<div class="tgme_channel_info">
  <div class="tgme_channel_info_header">
    <div class="tgme_channel_info_header_title_wrap"><div class="tgme_channel_info_header_title"><span dir="auto">CHANNEL TITLE</span></div></div>
  </div>
</div>
<section class="tgme_channel_history js-message_history">
<div class="tgme_widget_message_centered js-messages_more_wrap"><a href="/s/examplechan?before=1001" class="tme_messages_more js-messages_more" data-before="1001"></a></div>
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="examplechan/1001" data-view="OPAQUE">
  <div class="tgme_widget_message_user"><a href="https://t.me/examplechan"><i class="tgme_widget_message_user_photo bgcolor0" data-content="E"></i></a></div>
  <div class="tgme_widget_message_bubble">
    <div class="tgme_widget_message_author accent_color"><a class="tgme_widget_message_owner_name" href="https://t.me/examplechan"><span dir="auto">CHANNEL TITLE</span></a></div>
    <div class="tgme_widget_message_text js-message_text" dir="auto">MSG TEXT</div>
    <a class="tgme_widget_message_link_preview" href="https://example.com/x">
      <div class="link_preview_site_name accent_color" dir="auto">SITE</div>
      <div class="link_preview_title" dir="auto">MSG TEXT</div>
      <div class="link_preview_description" dir="auto">MSG TEXT</div>
    </a>
    <div class="tgme_widget_message_reactions js-message_reactions"><span class="tgme_reaction"><i class="emoji" style="background-image:url('//telegram.org/img/emoji/40/X.png')"><b>E</b></i>11</span><span class="tgme_reaction"><i class="emoji" style="background-image:url('//telegram.org/img/emoji/40/Y.png')"><b>E</b></i>1.2K</span></div>
    <div class="tgme_widget_message_footer compact js-message_footer">
      <div class="tgme_widget_message_info short js-message_info">
        <span class="tgme_widget_message_views">7.47K</span><span class="copyonly"> views</span><span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/examplechan/1001"><time datetime="2026-12-14T10:02:24+00:00" class="time">10:02</time></a></span>
      </div>
    </div>
  </div>
</div></div>
<div class="tgme_widget_message_wrap js-widget_message_wrap"><div class="tgme_widget_message text_not_supported_wrap js-widget_message" data-post="examplechan/1002" data-view="OPAQUE">
  <div class="tgme_widget_message_user"><a href="https://t.me/examplechan"><i class="tgme_widget_message_user_photo bgcolor0" data-content="E"></i></a></div>
  <div class="tgme_widget_message_bubble">
    <div class="tgme_widget_message_forwarded_from accent_color">Forwarded from <a class="tgme_widget_message_forwarded_from_name" href="https://t.me/otherchan/5"><span dir="auto">OTHER</span></a></div>
    <div class="tgme_widget_message_text js-message_text" dir="auto">MSG TEXT</div>
    <div class="tgme_widget_message_footer compact js-message_footer">
      <div class="tgme_widget_message_info short js-message_info">
        <span class="tgme_widget_message_views">999</span><span class="copyonly"> views</span><span class="tgme_widget_message_meta"><a class="tgme_widget_message_date" href="https://t.me/examplechan/1002"><time datetime="2026-12-14T11:30:00+00:00" class="time">11:30</time></a></span>
      </div>
    </div>
  </div>
</div></div>
</section>
</body></html>
```

Service-message variant (same wrapper): `<div class="tgme_widget_message text_not_supported_wrap service_message js-widget_message" data-post="examplechan/1003" ...>` followed by a bubble containing `tgme_widget_service_strong_text` and the same footer/`time[datetime]`. The forwarded-from block above is my reconstruction from the class names counted in 34 occurrences; I did not capture its exact nesting, so confirm it against a real saved page before locking the fixture. The two-message nesting for normal messages (user, bubble, author, text, link preview, reactions, footer, info, meta) was copied from a live page with text removed.

Gap to note: the "layout canary" channel should be one with views and reactions present, high volume and on every page (glassnode, cointelegraph, binance_announcements, bybit_announcements, cryptoquant_official all had both on 100 percent of page-1 messages).

### 2. Discourse `https://<host>/latest.json`

- Status 200, `content-type: application/json; charset=utf-8`; 30 topics per page (`per_page: 30`); body about 50 KB.
- Top-level keys: `users`, `primary_groups`, `flair_groups`, `topic_list`.
- `topic_list` keys: `can_create_topic`, `more_topics_url`, `per_page`, `topics`, `top_tags`, `filter` (key set may vary by Discourse version; the `more_topics_url` value looked like `/latest?no_definitions=true&page=1`, so page N is `/latest.json?page=N`, note the URL is not `.json`-suffixed and must be adapted).
- Topic fields seen: `id`, `title`, `fancy_title`, `slug`, `posts_count`, `reply_count`, `highest_post_number`, `created_at`, `last_posted_at`, `bumped`, `bumped_at`, `category_id`, `views`, `like_count`, `op_like_count`, `last_poster_username`, `pinned`, `pinned_globally`, `closed`, `archived`, `visible`, `tags`, `posters`, `excerpt`, `archetype`, `image_url`. Dates are ISO 8601 UTC with `Z` and milliseconds.
- Users: topic `posters` is an array of `{extras, description, user_id, primary_group_id, flair_group_id}`; the numeric `user_id` joins to the top-level `users` array entries `{id, username, name, avatar_template, trust_level, admin, moderator}`. So a stable per-user id is available without reading usernames (hash the numeric id). `posters[0].description` equals "Original Poster" for the topic creator. Only topic-level posters are exposed: latest.json gives creators and recent repliers per topic, not every post.
- Failures: gov.curve.fi 301 to gov.curve.finance, then 403 on latest.json. sky and 1inch hosts changed (301): forum.makerdao.com style names moved to forum.skyeco.com, gov.1inch.io to gov.1inch.network. Redirects must be handled or the list must store the final host.
- Caveat: `last_posted_at` is the newest of the top 30 bumped topics; "active in last 14 days" was judged from that.

### 3. RSS and Atom

- RSS 2.0: `rss > channel > item`; item children seen: `title`, `link`, `guid`, `pubDate` (RFC 822, e.g. `Tue, 15 Dec 2026 00:48:26 GMT`), `description`, `category`, `dc:creator` (author), `content:encoded` (full body, on some), `media:content`/`media:thumbnail`, `enclosure`, `atom:updated`. Two feeds had no namespaces at all (vitalik, ethblog). Namespace prefixes seen: `atom, content, dc, media, slash, sy, wfw, snf, googleplay, itunes, cc`.
- Atom: `feed > entry` with `title`, `id`, `link[@href]`, `published`, `updated` (ISO 8601 with `Z`), `author > name (+uri)`, `summary`, `content`, `category`, `rights`. Seen on Blockworks and Bitcoin Optech. Default namespace `http://www.w3.org/2005/Atom`.
- Content types seen: `application/xml`, `text/xml`, `application/rss+xml; charset=UTF-8`, `application/xml; charset=utf-8`. A 200 with `text/html` is a failure (seen on error pages).
- DOCTYPE: none of the 25 accepted feeds had a DOCTYPE in the first 4 KB; the only DOCTYPE hits were HTML error pages (404/500/redirect pages). A DOCTYPE refusal rule is safe to apply.
- Size: 14 KB to 2.0 MB (Delphi Substack 2.0 MB, Crypto Hayes 1.2 MB, Coin Metrics 1.0 MB, Bitcoin Optech 573 KB, Ethereum blog 527 KB with 653 items). Item counts 8 to 653.
- Date oddity: The Defiant had one scheduled item with a pubDate one day in the future; use min(date, now) when taking "newest".
- Redirects: 7 candidate URLs answered 301/308 (feed URL moved). One request per candidate was honoured, so the final URLs in seed-lists.md were checked only after reading the Location header and spending one more request each.
- Substack feeds: `/feed` returns 20 items, `application/xml; charset=utf-8`, namespaces `itunes`, `googleplay`, `content`, `dc`, `atom`.

### 4. Hacker News Algolia (verification result)

URL used (yesterday 2026-12-14 00:00 UTC = 1797206400, today 2026-12-15 00:00 UTC = 1797292800):
`https://hn.algolia.com/api/v1/search_by_date?tags=story&hitsPerPage=1000&numericFilters=created_at_i%3E%3D1797206400%2Ccreated_at_i%3C1797292800`

- Status 200, `content-type: application/json`.
- `nbHits` = 1213, `nbPages` = 1, `hitsPerPage` = 1000, `page` = 0, hits length = 1000. So ONE CALL DOES NOT COVER THE DAY: hits (1000) < nbHits (1213), and `nbPages` is 1, so page=1 would not help (Algolia caps a query at 1000 retrievable hits). The day must be split into time windows. Verified: two calls over 00:00 to 12:00 and 12:00 to 24:00 returned nbHits 384 and 829 (both under 1000, hits equal nbHits, sum 1213 which equals the full-day count), so "2 pages a day" in the design should be "2 or more windows a day"; busy days may need 3 or 4 (use 6-hour windows, and check hits == nbHits per window).
- Hit fields seen: `objectID`, `created_at`, `created_at_i`, `author`, `title`, `url` (present on 965 of 1000; missing for text posts), `story_text` (present on 98 of 1000), `points`, `num_comments`, `story_id`, `updated_at`, `children` (array of child ids, 454 of 1000), `_tags`, `_highlightResult`. Response-level keys: `exhaustive`, `exhaustiveNbHits`, `exhaustiveTypo`, `hitsPerPage`, `nbHits`, `nbPages`, `page`, `processingTimeMS`, `processingTimingsMS`, `query`, `serverTimeMS`, `hits`, `params` absent.
- `created_at_i` of all hits fell inside [yesterday 00:00, today 00:00). The numericFilters value must be percent-encoded (`>=` as `%3E%3D`, comma as `%2C`).

### 5. Request log summary

- Total requests: 216 (215 in `scripts/request-log.tsv` plus the initial reachability test of `https://t.me/s/telegram`, which returned 200). Budget 220.
- Breakdown by outcome: 200 x102, 302 x87 (all Telegram missing/preview-off), 301 x12 and 308 x3 (feed/forum moves; not followed automatically), 403 x4, 404 x3, 429 x1, 500 x1, no response x2.
- Failures of note: `solana.com/rss.xml` returned 429 on first request (no retry made); `lynalden.com/feed/`, `base.mirror.xyz` and `optimism.mirror.xyz` feeds, and `gov.curve.finance/latest.json` returned 403. `weekinethereumnews.com/feed/` and `research.blockworks.co/feed` returned curl errors 60 and 56 (TLS verification/proxy; counted as failures, not retried because the failure was not a timeout). `rekt.news/rss.xml` returned 500.
- No Telegram blocking or rate limit seen across about 140 t.me requests at 1 per 2 s. No 429 from t.me.
- Rate: the script enforces at least 2.05 s between request starts within a run (max 0.49 requests per second). The log timestamps are written when a request finishes, so completion-to-completion gaps vary; the smallest logged gap was 0.55 s because a fast response followed a slow one. Between two script runs launched in the same shell command (feeds2 then forums, hn_split then forums2) the first request of the second run was not delayed, so those boundary gaps may have been under 2 s. No retry was needed for timeouts.
- Browser UA, cookies, login, keys: none used. Redirects were not followed automatically (curl without -L); the 302 body from t.me carries a `set-cookie` that was ignored.
- Raw bodies were cached outside the research folder (`/tmp/p1b-raw`) and not included in these files.
