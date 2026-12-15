# Zero-cost narrative pipeline P1b: seed lists and response shapes

- **Status:** r2, 15-12-26 (r1 had tables only; PVL cycle 1 found it not buildable). The owner approves these lists once, as batch cards (PLAN-P1b WP5). Until then nothing here is collected.
- **How it was made:** two research passes, every entry checked with one real request from the cloud (honest User-Agent, at least 2 s apart, redirects not followed). Only structure, counts, dates and ids were recorded. No message text, title or username is stored here.
- **What the three JSON blocks are:** the seed files, copied verbatim by PLAN step 3 to `api/data/attention/list_seeds/telegram_channels.seed.json`, `news_feeds.seed.json` and `discourse_forums.seed.json`. Each is `{schema, entries}` in the overlay entry shape of PLAN step 13 without `proposal_id` and `decided_at` (the batch builder stamps those). The builder never derives or edits them.
- **Voice independence (SPEC amendment A-P1b-1, owner decision 1):** every Telegram entry has a `kind` from the closed set `news-wire`, `research`, `onchain`, `trader`, `defi`, `memecoin`, `airdrop`, `ecosystem-community`, `asia-desk`, `aggregator`. Kinds `project` and `exchange` are refused (reason code `xk`); at most 5 `news-wire`, 20 `aggregator` (12 seeded plus headroom; syndication voices count once per dedupe cluster), 20 of any other kind. Official project channels and exchange notice channels are in the Excluded table. News entries carry `origin` (`independent` for feeds and newsletters, `forum` for Discourse); project-run blogs (`origin` project) are refused the same way. Discourse forums are single-protocol by nature and stay (SPEC: governance forums are an early source).
- **Fields:** `label` (a name only where the identity is known, else the handle), `kind`, `niche` (free text, display only), `url` (news), `terms_host` (the host whose terms the owner reads; `telegram.org` for every Telegram entry; shown on every card line), `origin` (news), `canary` (3 Telegram canaries and 3 RSS canaries marked).
- **Cross-source overlap (owner decision 4):** cointelegraph, the block and coindesk appear in Telegram and in RSS. Each source counts them separately; nothing is merged across sources.

## Seed file 1: Telegram channels (37 entries)

```json
{
  "schema": "llm-approved-telegram-channels-v1",
  "entries": {
    "wublockchainenglish": {"label": "Wu Blockchain", "kind": "asia-desk", "niche": "asia market news desk", "terms_host": "telegram.org"},
    "cointelegraph": {"label": "Cointelegraph", "kind": "news-wire", "niche": "general news wire", "terms_host": "telegram.org", "canary": true},
    "watcherguru": {"label": "Watcher Guru", "kind": "news-wire", "niche": "headline wire", "terms_host": "telegram.org"},
    "the_block_crypto": {"label": "The Block", "kind": "news-wire", "niche": "news and research outlet", "terms_host": "telegram.org"},
    "coindeskglobal": {"label": "CoinDesk Global", "kind": "news-wire", "niche": "general news wire", "terms_host": "telegram.org"},
    "www_bitcoin_com": {"label": "Bitcoin.com News", "kind": "news-wire", "niche": "bitcoin news wire", "terms_host": "telegram.org"},
    "onecryptofeed": {"label": "onecryptofeed", "kind": "aggregator", "niche": "news aggregator", "terms_host": "telegram.org"},
    "cryptodifferlite": {"label": "cryptodifferlite", "kind": "aggregator", "niche": "news aggregator", "terms_host": "telegram.org"},
    "cryptofuse3": {"label": "cryptofuse3", "kind": "aggregator", "niche": "news and airdrop aggregator", "terms_host": "telegram.org"},
    "ahboyashreads": {"label": "ahboyashreads", "kind": "aggregator", "niche": "curated daily reads", "terms_host": "telegram.org"},
    "unfolded": {"label": "unfolded", "kind": "aggregator", "niche": "news aggregator", "terms_host": "telegram.org"},
    "web3newsfeed": {"label": "web3newsfeed", "kind": "aggregator", "niche": "web3 news aggregator", "terms_host": "telegram.org"},
    "thecryptoexpress": {"label": "thecryptoexpress", "kind": "aggregator", "niche": "market news aggregator", "terms_host": "telegram.org"},
    "treenewsfeed": {"label": "Tree News Feed", "kind": "aggregator", "niche": "short headline aggregator", "terms_host": "telegram.org"},
    "cryptoranknews": {"label": "CryptoRank News", "kind": "aggregator", "niche": "data vendor news desk", "terms_host": "telegram.org"},
    "coingeckonews": {"label": "CoinGecko News", "kind": "aggregator", "niche": "data vendor news channel", "terms_host": "telegram.org"},
    "coincodex": {"label": "CoinCodex", "kind": "aggregator", "niche": "market data and news channel", "terms_host": "telegram.org"},
    "layergg": {"label": "layergg", "kind": "ecosystem-community", "niche": "news and ecosystem desk", "terms_host": "telegram.org"},
    "cryptodep": {"label": "cryptodep", "kind": "aggregator", "niche": "project news and partnerships", "terms_host": "telegram.org"},
    "glassnode": {"label": "Glassnode", "kind": "onchain", "niche": "on-chain analytics", "terms_host": "telegram.org", "canary": true},
    "cryptoquant_official": {"label": "CryptoQuant", "kind": "onchain", "niche": "on-chain analytics", "terms_host": "telegram.org", "canary": true},
    "cryptoquant_alert": {"label": "CryptoQuant Alerts", "kind": "onchain", "niche": "on-chain alerts", "terms_host": "telegram.org"},
    "drops_analytics": {"label": "drops_analytics", "kind": "onchain", "niche": "whale flows", "terms_host": "telegram.org"},
    "onchainlens": {"label": "onchainlens", "kind": "onchain", "niche": "on-chain flow tracker", "terms_host": "telegram.org"},
    "defimon_alerts": {"label": "defimon_alerts", "kind": "onchain", "niche": "defi security alerts", "terms_host": "telegram.org"},
    "officer_cia": {"label": "officer_cia", "kind": "research", "niche": "web3 security commentary", "terms_host": "telegram.org"},
    "cryptonarratives1": {"label": "cryptonarratives1", "kind": "research", "niche": "market narratives commentary", "terms_host": "telegram.org"},
    "cookiesreads": {"label": "cookiesreads", "kind": "research", "niche": "research highlights digest", "terms_host": "telegram.org"},
    "coinbureau": {"label": "Coin Bureau", "kind": "research", "niche": "research and education desk", "terms_host": "telegram.org"},
    "venture": {"label": "venture", "kind": "research", "niche": "vc funding digest", "terms_host": "telegram.org"},
    "eightblocks": {"label": "eightblocks", "kind": "research", "niche": "research news", "terms_host": "telegram.org"},
    "defimillion": {"label": "defimillion", "kind": "defi", "niche": "defi tips and signals", "terms_host": "telegram.org"},
    "defiprime": {"label": "defiprime", "kind": "defi", "niche": "defi news and yields", "terms_host": "telegram.org"},
    "airdropdetective": {"label": "airdropdetective", "kind": "airdrop", "niche": "airdrop and launch tracker", "terms_host": "telegram.org"},
    "airdropinspector": {"label": "airdropinspector", "kind": "airdrop", "niche": "airdrop tracker", "terms_host": "telegram.org"},
    "airdrops_io": {"label": "Airdrops.io", "kind": "airdrop", "niche": "airdrop tracker", "terms_host": "telegram.org"},
    "icodrops": {"label": "ICO Drops", "kind": "airdrop", "niche": "ico and launch tracker", "terms_host": "telegram.org"}
  }
}
```

Counts by kind: news-wire 5, aggregator 12, onchain 6, research 6, airdrop 4, defi 2, asia-desk 1, ecosystem-community 1; trader and memecoin are empty (the searchable candidates were paid, signal or pump channels, or answered a redirect). Canaries (views and reactions on 100 percent of page-1 messages): glassnode, cryptoquant_official, cointelegraph. Handles are stored lower-case (t.me handles are case-insensitive).

## Seed file 2: news feeds and newsletters (15 rss, 23 newsletters)

```json
{
  "schema": "llm-approved-news-sources-v1",
  "entries": {
    "news-coindesk": {"label": "CoinDesk", "kind": "rss", "niche": "general news", "url": "https://www.coindesk.com/arc/outboundfeeds/rss/", "terms_host": "coindesk.com", "origin": "independent", "canary": true},
    "news-cointelegraph": {"label": "Cointelegraph", "kind": "rss", "niche": "general news", "url": "https://cointelegraph.com/rss", "terms_host": "cointelegraph.com", "origin": "independent", "canary": true},
    "news-decrypt": {"label": "Decrypt", "kind": "rss", "niche": "general news", "url": "https://decrypt.co/feed", "terms_host": "decrypt.co", "origin": "independent", "canary": true},
    "news-theblock": {"label": "The Block", "kind": "rss", "niche": "general news", "url": "https://www.theblock.co/rss.xml", "terms_host": "theblock.co", "origin": "independent"},
    "news-cryptoslate": {"label": "CryptoSlate", "kind": "rss", "niche": "general news", "url": "https://cryptoslate.com/feed/", "terms_host": "cryptoslate.com", "origin": "independent"},
    "news-beincrypto": {"label": "BeInCrypto", "kind": "rss", "niche": "general news", "url": "https://beincrypto.com/feed/", "terms_host": "beincrypto.com", "origin": "independent"},
    "news-thedefiant": {"label": "The Defiant", "kind": "rss", "niche": "defi news", "url": "https://thedefiant.io/api/feed", "terms_host": "thedefiant.io", "origin": "independent"},
    "news-dlnews": {"label": "DL News", "kind": "rss", "niche": "defi news", "url": "https://www.dlnews.com/arc/outboundfeeds/rss/", "terms_host": "dlnews.com", "origin": "independent"},
    "news-cryptobriefing": {"label": "Crypto Briefing", "kind": "rss", "niche": "general news", "url": "https://cryptobriefing.com/feed/", "terms_host": "cryptobriefing.com", "origin": "independent"},
    "news-bitcoinist": {"label": "Bitcoinist", "kind": "rss", "niche": "bitcoin news", "url": "https://bitcoinist.com/feed/", "terms_host": "bitcoinist.com", "origin": "independent"},
    "news-protos": {"label": "Protos", "kind": "rss", "niche": "general news", "url": "https://protos.com/feed/", "terms_host": "protos.com", "origin": "independent"},
    "news-unchained": {"label": "Unchained", "kind": "rss", "niche": "general news", "url": "https://unchainedcrypto.com/feed/", "terms_host": "unchainedcrypto.com", "origin": "independent"},
    "news-blockworks": {"label": "Blockworks", "kind": "rss", "niche": "general news", "url": "https://blockworks.com/feed", "terms_host": "blockworks.com", "origin": "independent"},
    "news-bitcoinmagazine": {"label": "Bitcoin Magazine", "kind": "rss", "niche": "bitcoin news", "url": "https://bitcoinmagazine.com/feed", "terms_host": "bitcoinmagazine.com", "origin": "independent"},
    "news-utoday": {"label": "U.Today", "kind": "rss", "niche": "general news", "url": "https://u.today/rss.php", "terms_host": "u.today", "origin": "independent"},
    "nl-bankless": {"label": "Bankless", "kind": "newsletter", "niche": "defi newsletter", "url": "https://www.bankless.com/rss/feed", "terms_host": "bankless.com", "origin": "independent"},
    "nl-cryptohayes": {"label": "Crypto Hayes", "kind": "newsletter", "niche": "macro newsletter", "url": "https://cryptohayes.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-vitalik": {"label": "Vitalik Buterin blog", "kind": "newsletter", "niche": "ethereum research blog", "url": "https://vitalik.eth.limo/feed.xml", "terms_host": "vitalik.eth.limo", "origin": "independent"},
    "nl-bitcoinops": {"label": "Bitcoin Optech", "kind": "newsletter", "niche": "bitcoin protocol newsletter", "url": "https://bitcoinops.org/feed.xml", "terms_host": "bitcoinops.org", "origin": "independent"},
    "nl-coinmetrics": {"label": "Coin Metrics State of the Network", "kind": "newsletter", "niche": "on-chain research", "url": "https://coinmetrics.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-chainalysis": {"label": "Chainalysis blog", "kind": "newsletter", "niche": "on-chain analytics blog", "url": "https://www.chainalysis.com/blog/feed/", "terms_host": "chainalysis.com", "origin": "independent"},
    "nl-delphi": {"label": "Delphi Digital", "kind": "newsletter", "niche": "research newsletter", "url": "https://delphidigital.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-glassnode": {"label": "Glassnode Insights", "kind": "newsletter", "niche": "on-chain research", "url": "https://research.glassnode.com/rss/", "terms_host": "glassnode.com", "origin": "independent"},
    "nl-checkonchain": {"label": "Checkonchain", "kind": "newsletter", "niche": "on-chain research", "url": "https://newsletter.checkonchain.com/feed", "terms_host": "checkonchain.com", "origin": "independent"},
    "nl-bowtiedbull": {"label": "BowTied Bull", "kind": "newsletter", "niche": "market newsletter", "url": "https://bowtiedbull.io/feed", "terms_host": "bowtiedbull.io", "origin": "independent"},
    "nl-sightbringer": {"label": "Signal Core", "kind": "newsletter", "niche": "market newsletter", "url": "https://sightbringer.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-blockchainbacker": {"label": "Blockchain Backer", "kind": "newsletter", "niche": "market newsletter", "url": "https://blockchainbacker.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-arbletter": {"label": "ARB Letter", "kind": "newsletter", "niche": "market newsletter", "url": "https://arbletter.arbitrageandy.us/feed", "terms_host": "arbitrageandy.us", "origin": "independent"},
    "nl-pomp": {"label": "The Pomp Letter", "kind": "newsletter", "niche": "market newsletter", "url": "https://pomp.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-willywoo": {"label": "Bitcoin Vector Lite", "kind": "newsletter", "niche": "bitcoin analytics", "url": "https://willywoo.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-defieducation": {"label": "DeFi Education", "kind": "newsletter", "niche": "defi newsletter", "url": "https://defieducation.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-10x": {"label": "10x Research", "kind": "newsletter", "niche": "market research", "url": "https://post.10xresearch.com/feed", "terms_host": "10xresearch.com", "origin": "independent"},
    "nl-temporos": {"label": "Temporos Research", "kind": "newsletter", "niche": "market research", "url": "https://www.temporosresearch.com/feed", "terms_host": "temporosresearch.com", "origin": "independent"},
    "nl-bitcoinstrategy": {"label": "BitcoinStrategy", "kind": "newsletter", "niche": "bitcoin analytics", "url": "https://bitcoinstrategy.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-techdev": {"label": "TechDev Newsletter", "kind": "newsletter", "niche": "macro and ta", "url": "https://newsletter.techdev52.com/feed", "terms_host": "techdev52.com", "origin": "independent"},
    "nl-ecoinometrics": {"label": "Ecoinometrics", "kind": "newsletter", "niche": "bitcoin analytics", "url": "https://ecoinometrics.substack.com/feed", "terms_host": "substack.com", "origin": "independent"},
    "nl-bitcoindata": {"label": "Bitcoin Data Newsletter", "kind": "newsletter", "niche": "bitcoin analytics", "url": "https://www.bitcoindatanewsletter.com/feed", "terms_host": "bitcoindatanewsletter.com", "origin": "independent"},
    "nl-edofarina": {"label": "Edo Farina Crypto", "kind": "newsletter", "niche": "xrp newsletter", "url": "https://edofarina.substack.com/feed", "terms_host": "substack.com", "origin": "independent"}
  }
}
```

Canaries (RSS): news-coindesk, news-cointelegraph, news-decrypt. Dropped by the independence rule: `nl-lido` (Lido blog) and `nl-ethblog` (Ethereum Foundation blog) are project-run. Depth risk: the night run needs the oldest item of a feed to be older than the day start (about 28.5 hours back at the 04:30 retry); feeds with 8 to 12 items (bitcoinist, cryptoslate, protos, unchained, bitcoinmagazine, beincrypto) may be too shallow. P-11 prints the measured depth; a feed that stays shallow is suspended after 3 days and proposed for removal by the runner. `nl-delphi` (2.04 MB) and `nl-cryptohayes` (1.25 MB) are within the 4 MB cap.

## Seed file 3: Discourse forums (15 entries)

```json
{
  "schema": "llm-approved-news-sources-v1",
  "entries": {
    "forum-uniswap": {"label": "Uniswap governance", "kind": "discourse", "niche": "governance forum", "url": "https://gov.uniswap.org/", "terms_host": "gov.uniswap.org", "origin": "forum"},
    "forum-aave": {"label": "Aave governance", "kind": "discourse", "niche": "governance forum", "url": "https://governance.aave.com/", "terms_host": "governance.aave.com", "origin": "forum"},
    "forum-arbitrum": {"label": "Arbitrum forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.arbitrum.foundation/", "terms_host": "forum.arbitrum.foundation", "origin": "forum"},
    "forum-optimism": {"label": "Optimism governance", "kind": "discourse", "niche": "governance forum", "url": "https://gov.optimism.io/", "terms_host": "gov.optimism.io", "origin": "forum"},
    "forum-compound": {"label": "Compound forum", "kind": "discourse", "niche": "governance forum", "url": "https://www.comp.xyz/", "terms_host": "comp.xyz", "origin": "forum"},
    "forum-lido": {"label": "Lido research forum", "kind": "discourse", "niche": "governance forum", "url": "https://research.lido.fi/", "terms_host": "research.lido.fi", "origin": "forum"},
    "forum-sky": {"label": "Sky forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.skyeco.com/", "terms_host": "forum.skyeco.com", "origin": "forum"},
    "forum-ens": {"label": "ENS discussion", "kind": "discourse", "niche": "governance forum", "url": "https://discuss.ens.domains/", "terms_host": "discuss.ens.domains", "origin": "forum"},
    "forum-gnosis": {"label": "Gnosis forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.gnosis.io/", "terms_host": "forum.gnosis.io", "origin": "forum"},
    "forum-polygon": {"label": "Polygon forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.polygon.technology/", "terms_host": "forum.polygon.technology", "origin": "forum"},
    "forum-dydx": {"label": "dYdX forum", "kind": "discourse", "niche": "governance forum", "url": "https://dydx.forum/", "terms_host": "dydx.forum", "origin": "forum"},
    "forum-balancer": {"label": "Balancer forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.balancer.fi/", "terms_host": "forum.balancer.fi", "origin": "forum"},
    "forum-starknet": {"label": "Starknet community", "kind": "discourse", "niche": "governance forum", "url": "https://community.starknet.io/", "terms_host": "community.starknet.io", "origin": "forum"},
    "forum-celo": {"label": "Celo forum", "kind": "discourse", "niche": "governance forum", "url": "https://forum.celo.org/", "terms_host": "forum.celo.org", "origin": "forum"},
    "forum-1inch": {"label": "1inch governance", "kind": "discourse", "niche": "governance forum", "url": "https://gov.1inch.network/", "terms_host": "gov.1inch.network", "origin": "forum"}
  }
}
```

Forum hosts are the final hosts after redirects (sky and 1inch moved). `gov.curve.finance` answered 403 and is rejected. Page N of a forum is `/latest.json?page=N`.

## Excluded by rule (never in a seed; named in a PLAN test)

| handle | reason |
|---|---|
| arbitrum, toncoin, bnbchain, seinetwork, hyperliquid_announcements | official project channels (kind `project`, code `xk`) |
| bybit_announcements, binance_announcements, bitget_announcements, kucoin_news, upbit_news | exchange notice channels (kind `exchange`, code `xk`) |
| alpha_feed | promotional, 0.2 posts/day |
| laevitas, msgeth, misttrack_alert | bot-rate data or alert feeds (about 470, 68 and 770 posts/day), no reactions |

## Held out of the seed by the PLAN author (listed by research r2, not in the JSON)

| handle | reason |
|---|---|
| theblockbeats | 251 posts/day: five pages (about 100 messages) never reach the day start, so it would be permanently not reached; a candidate again only if the page cap is raised |
| binanceresearch | run by an exchange: the same independence concern as the exchange channels |
| web3key_eng | 0.2 posts/day, below the 0.3 threshold research used |

## Rejected (summary of both passes)

- Telegram: 159 probed handles answered a 302 to the profile page (87 in pass 1, 72 in pass 2; missing, wrong or preview disabled, indistinguishable), many more were stale (months to years) or had 0.0 to 0.3 posts/day, and several were a near duplicate of a kept channel (cryptoworldnews of watcherguru, crypto_fdnew of cryptofuse3, icospeaksnews of defimillion). Eight fresh general wires are in reserve because the wire cap is reached (coingape, cryptodotnews, utoday_en, cryptobriefing, cryptopotato, cryptoslatenews, cryptodaily, bitcoinmagazinetelegram), plus coinjournal.
- Newsletters: stale (2019 to 2025), HTTP 301, 308, 403, 404, 429, 500, or no answer in 15 s. Four fresh feeds are in reserve because their crypto focus is unconfirmed (nl-generalist, nl-thepivot, nl-marmot, nl-thebitcoinlayer).
- Discourse: curve (403 after a 301). The full per-handle list of both passes is in the research request logs, not repeated here.

## Coverage notes

- 37 independent Telegram channels (target 40 to 50 not reached; trader and memecoin niches are empty). With the 30-channel switch-on bar the list has 7 spare; the runner proposes candidate additions from the forwarded-from tally.
- 38 feeds and newsletters and 15 forums against the news switch-on bar (10 feeds and 8 forums).
- Telegram first page is 20 messages: aggregators at 15 to 46 posts/day need `?before=` paging inside the closed day (page cap 5). Low-volume channels (0.1 to 0.3 posts/day) mostly yield a measured 0.
- Aggregator, vendor-run and fund-run channels (cryptoranknews, coingeckonews, coincodex, venture) are kept as independent voices by research judgement; the owner sees each on the card.
- Several r2 kinds and niches come from directory labels or handles only; message content was not read.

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

- **PLAN r2 rule for the day fetch (owner decision 3):** split the closed UTC day into windows, start with 2 x 12 h, bisect a window until `len(hits) == nbHits` and `nbHits <= 1000`, cap 8 windows; over the cap the day is not reached. No page parameter is used.

## Request summaries

### Pass 1 (r1)

- Total requests: 216 (215 in `scripts/request-log.tsv` plus the initial reachability test of `https://t.me/s/telegram`, which returned 200). Budget 220.
- Breakdown by outcome: 200 x102, 302 x87 (all Telegram missing/preview-off), 301 x12 and 308 x3 (feed/forum moves; not followed automatically), 403 x4, 404 x3, 429 x1, 500 x1, no response x2.
- Failures of note: `solana.com/rss.xml` returned 429 on first request (no retry made); `lynalden.com/feed/`, `base.mirror.xyz` and `optimism.mirror.xyz` feeds, and `gov.curve.finance/latest.json` returned 403. `weekinethereumnews.com/feed/` and `research.blockworks.co/feed` returned curl errors 60 and 56 (TLS verification/proxy; counted as failures, not retried because the failure was not a timeout). `rekt.news/rss.xml` returned 500.
- No Telegram blocking or rate limit seen across about 140 t.me requests at 1 per 2 s. No 429 from t.me.
- Rate: the script enforces at least 2.05 s between request starts within a run (max 0.49 requests per second). The log timestamps are written when a request finishes, so completion-to-completion gaps vary; the smallest logged gap was 0.55 s because a fast response followed a slow one. Between two script runs launched in the same shell command (feeds2 then forums, hn_split then forums2) the first request of the second run was not delayed, so those boundary gaps may have been under 2 s. No retry was needed for timeouts.
- Browser UA, cookies, login, keys: none used. Redirects were not followed automatically (curl without -L); the 302 body from t.me carries a `set-cookie` that was ignored.
- Raw bodies were cached outside the research folder (`/tmp/p1b-raw`) and not included in these files.


### Pass 2 (r2)

- Probed 2026-12-15 (UTC), honest UA, no redirect following, 15 s timeout, 2.05 s between request starts. Script requests: 175 (t.me/s 146, feeds 29); statuses 200 x99, 302 x72 (all t.me/s), 301 x2, 308 x1, 404 x1; no timeouts, no retries. Handles and feeds already probed in pass 1 were not requested again.
- Non-script fetches: 11 directory or listicle pages through the WebFetch tool (its own User-Agent; tgstat and telemetr answered 403, two others 522 and 404), above the stated caps of 6 (Telegram) and 4 (Substack) directory pages. Total about 186 of 200 requests. WebSearch: 6 searches (cap 10).
- Process note: the directory pages are not in the request log; message content was never read or stored.
