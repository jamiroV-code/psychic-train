# Data tracks B03 review (unlock curation) and governance spaces, 17-12-26

Batch B03: the 55 universe coins without a curated unlock file (`identity.json` 76 coins, 21 curated in B01-B02). Curated 2026-12-17 by worker CurateB03 from each project's own pages only (no aggregator, no news, no CoinGecko value). Every entry is written with `review.status = "proposed"`; nothing is effective until the owner ticks it and `approve` runs.

`pair_trading_unlock_review.py check` on the branch: 76 entries, 0 with problems, 21 effective. Full detail per coin: `uv run --project api python api/scripts/pair_trading_unlock_review.py show --batch B03`.

How to answer: tick a coin to approve its entry as written; leave it unticked to keep it proposed; write a change and its reason next to the coin to have it changed first. `not-yet-researched` rows can be approved too (they then read "not yet researched" with the reason in this file), as SUI and ONDO were in B02.

Outcomes: continuous-emission 18, no-schedule-published 17, has-schedule 6, not-yet-researched 14.

## Part 1: coins

| Tick | Coin | Outcome / kind | Events | Cited URL | Quoted label (page's own words) | Notes |
|---|---|---|---|---|---|---|
| [x] | `arbitrum` (ARB) | has-schedule: continuous-emission x3 | 3 | https://docs.arbitrum.foundation/airdrop-eligibility-distribution | all investor and team tokens are subject to 4 year lockups, with the first unlocks happening one year after the token generation event (3/16/2023) and then monthly unlocks for the remaining three years | Monthly team and investor unlocks are recorded as yearly figures with an end date: one month's amount (2,020,500,000 / 36 for the team, 1,314,750,000 / 36 for investors) is not always a whole decimal. Remaining months: 16 Jan, 16 Feb, 16 Mar 2027. |
| [ ] | `aster-2` (ASTER) | has-schedule: continuous-emission | 1 | https://docs.asterdexcorp.com/usdaster-token/tokenomics | The cliff on the Team allocation will be extended by 12 months, from September 17, 2026 to September 17, 2027. ... Vesting: 40 months of linear distribution (10,000,000 $ASTER per month) | docs.asterdex.com redirects to docs.asterdexcorp.com. The page also says 'Cliff: 12 months from September 17, 2027', which could put the start one year later; owner to confirm. Ecosystem allocation moved to a staking emission model with no stated amount; treasury 'remains fully locked until utilized via governance'. |
| [x] | `layerzero` (ZRO) | has-schedule: continuous-emission x2, rate-based-issuance | 3 | https://info.layerzero.foundation/introducing-zro-d39df554a9b7 | Strategic Partners, which include investors and advisors, are subject to a three-year vesting period with a one-year lock and a monthly unlock over the following two years. | The post names 'June 20' as the claim date without a year; [INFERENCE: 20 June 2024, the post's launch]. The 1%/yr gross issuance is a chart label on the tokenomics page (stat-card quote). |
| [ ] | `morpho` (MORPHO) | has-schedule: continuous-emission x2 | 2 | https://docs.morpho.org/learn/governance/morpho-token/ | Cohort 3: 6.7% allocated over 2 year linear vest, following a 1 year lockup from 21 November 2024. ... 15.2% of MORPHO tokens have been allocated to Morpho’s founders ... 100% is vested by 17 May 2028 at the latest. | Founders' start depends on the 'transferability date' (not stated on the page; [INFERENCE: 21 Nov 2024], which would end the vest by 21 Nov 2027): the row uses the page's latest bound; owner to confirm. Early contributors (4.9%) have no stated dates and are not recorded. |
| [x] | `render-token` (RENDER) | has-schedule: continuous-emission | 1 | https://github.com/rendernetwork/RNPs/blob/main/RNP-025.md | Year 4 emissions are scheduled to decrease from 5.9M RENDER to 4.56M RENDER | The yearly total is scheduled; its split across recipients is a proposal (RNP-025). The recipient label joins the two allocation lines of the page. |
| [x] | `world-liberty-financial` (WLFI) | has-schedule: continuous-emission | 1 | https://docs.worldlibertyfinancial.com/wlfi-token/unlock-wlfi | Total early supporter tokens subject to this schedule 17,043,666,558 WLFI \| Unlock type 2-year cliff, then 2-year linear unlock | Dates are 'on or around' the proposal date. Co-founder (30%) and team (3.507%) allocations: 'locked at launch with an unlock schedule to be determined' (tokenomics page); not recorded. |
| [x] | `beldex` (BDX) | continuous-emission: continuous-emission | 1 | https://beldex.io/whitepaper.pdf | The Beldex block reward is set to a constant value of 6.5 BDX. | Node reward is the other 10% of each block reward. |
| [x] | `bitcoin-cash` (BCH) | continuous-emission: continuous-emission | 1 | https://bitcoincash.org/en/about-bitcoin-cash/ | 21 million BCH is the most that can ever be issued. Miners earn newly issued BCH (the block subsidy) and transaction fees. | BCH halving 5 at height 1,050,000 [INFERENCE: about 2028]; the source code was read on raw.githubusercontent.com (the github.com blob page is cut short) and is cited by its github.com page. |
| [x] | `blockstack` (STX) | continuous-emission: continuous-emission | 1 | https://docs.stacks.co/learn/network-fundamentals/technical-specifications | Coinbase reward: 1,000 STX per Bitcoin block, with no scheduled reductions. |  |
| [x] | `canton-network` (CC) | continuous-emission: rate-based-issuance | 1 | https://www.canton.network/insights-and-resources/canton-coin-rewarding-utility | Minting: New coins can be minted as rewards based on a participant’s activity on the network, every 10 minutes | Rule only: neither page states the current yearly ceiling (amuletToIssuePerYear) as a number; docs.canton.network/.../canton-coin-tokenomics redirects to tokenomics-of-gsync. |
| [x] | `cardano` (ADA) | continuous-emission: rate-based-issuance | 1 | https://docs.cardano.org/about-cardano/explore-more/monetary-policy | A fixed percentage (ρ) of the remaining ada reserves is added to that pot. ... eventually, the value assigned was 0.3%. | Rule only: ρ = 0.3% of remaining reserves per epoch (5 days), not a yearly rate; no per-year figure recorded. |
| [x] | `cosmos` (ATOM) | continuous-emission: rate-based-issuance | 1 | https://docs.cosmos.network/hub/latest/delegators/delegator-faq | Inflation moves between 7 and 10 percent a year depending on how much of the supply is bonded, targeting 67 percent bonded. It is at the 10 percent ceiling now. |  |
| [x] | `dash` (DASH) | continuous-emission: rate-based-issuance | 1 | https://docs.dash.org/en/stable/docs/user/introduction/features.html | Block subsidy decreases by 7.14% per year | Rule only: the current block subsidy is not stated on the page. |
| [x] | `ethereum-classic` (ETC) | continuous-emission: rate-based-issuance | 1 | https://ethereumclassic.org/why-classic/sound-money/ | The emission schedule, also known as 5M20, reduces the block reward by 20% every 5,000,000 blocks. | Rule only: the page's era table stops at Era 5 (block 20,000,001, 2.048 ETC, est. 2024-05-07; 'N+5,000,000 -20%'); the current era is not stated, so no per-year figure is recorded. |
| [x] | `filecoin` (FIL) | continuous-emission: rate-based-issuance | 1 | https://filecoin.io/blog/understanding-filecoin-circulating-supply | Simple Minting: 330M FIL tokens are released on a 6 year half-life based on time. | Rule only. Protocol Labs (300M) and Filecoin Foundation (100M) vested 'linearly over 6 years, beginning at network launch' (ended [INFERENCE: October 2026]); SAFT vesting ended. Baseline minting (up to 770M) depends on network performance and has no time schedule. |
| [x] | `injective-protocol` (INJ) | continuous-emission: rate-based-issuance | 1 | https://docs.injective.network/developers-native/core/mint | allow for a flexible inflation rate determined by market demand targeting a particular bonded-stake ratio | Rule only: the parameter values on the page are the generic module examples ('uatom'), not Injective's live values, so no numbers are filled. |
| [x] | `internet-computer` (ICP) | continuous-emission: rate-based-issuance | 1 | https://docs.internetcomputer.org/concepts/network-economics/ | At genesis: rewards are calibrated to distribute roughly 10% of total supply per year in annualized terms. Over 8 years: the rate declines to approximately 5% per year. | Rule only (the page states the start and end of the decline, not the current rate). The 2026 'Mission 70' white paper may change rewards; not used (a proposal paper). |
| [x] | `monero` (XMR) | continuous-emission: continuous-emission | 1 | https://www.getmonero.org/resources/moneropedia/tail-emission.html | Block rewards gradually dropped until tail emission commenced at the end of May 2022. At this point, rewards will stay fixed at 0.6 XMR or less* per block. |  |
| [x] | `polkadot` (DOT) | continuous-emission: rate-based-issuance | 1 | https://developers.polkadot.com/wiki/learn/learn-DOT/ | inflation steps down every two years — 13.14% of the remaining gap to the 2.1 billion DOT cap every two years, with the first step on 14 March 2026 | wiki.polkadot.com redirects to developers.polkadot.com; the page's older 120,000,000 DOT/yr figure is marked by the page as the earlier model. |
| [x] | `polygon-ecosystem-token` (POL) | continuous-emission: rate-based-issuance | 1 | https://docs.polygon.technology/pos/concepts/tokens/pol | This results in an effective 2% annual POL emission beginning after June 2025. |  |
| [x] | `venice-token` (VVV) | continuous-emission: continuous-emission | 1 | https://venice.ai/blog/tokenomics-update-credit-burns-and-diem-supply-expansion | VVV emissions are being reduced from 3M VVV/year to 2M VVV/year ... another 500k cut on October 1 (to 2M VVV/year). |  |
| [x] | `worldcoin-wld` (WLD) | continuous-emission: continuous-emission x2 | 2 | https://world.org/blog/announcements/tokenomics-milestone-wld-unlock-rate-to-decrease-by-43-in-july | On July 24, 2026, the WLD token unlock rate will decrease by 43% under the existing unlock schedules. As before, WLD tokens will continue unlocking daily in a linear fashion, with no unlock cliff. | Daily unlock rates recorded open-ended: the post states no end date. The whitepaper says any inflation can start at the earliest on July 24, 2038. |
| [x] | `xdce-crowd-sale` (XDC) | continuous-emission: continuous-emission | 1 | https://docs.xdc.network/xdcchain/rewards/ | 1 Epoch = 900 blocks (~30 minutes) \| Epochs per day = 48 \| Total Epoch Reward 5,000 XDC | The page is titled work in progress; the epoch reward is a table value. |
| [x] | `zcash` (ZEC) | continuous-emission: continuous-emission | 1 | https://zips.z.cash/zip-1015 | This ZIP proposes the allocation of a percentage of the Zcash block subsidy, post-November 2024 halving, split between Zcash Community Grants (ZCG) and an in-protocol "lockbox." | Recipient label from ZIP 1015 (miners receive the rest). Next halving [INFERENCE: about 2028]. |
| [x] | `algorand` (ALGO) | no-schedule-published: - | 0 | https://algorand.co/faqs-about-algorand | While all 10 billion ALGO were created at launch, the circulating supply will increase as pre-minted tokens unlock and are distributed. | No dated unlock amounts on the page (it sends readers to CoinMarketCap for supply). Foundation-funded block bonus: 'Starting at 10 Algo per block, this bonus will decay by 1% every millionth block ... until January 2028' (pre-minted ALGO, not issuance). |
| [x] | `bitget-token` (BGB) | no-schedule-published: - | 0 | https://www.bitget.com/support/articles/12560603825198 | Bitget will send an equivalent amount of BGB to a burn address, permanently removing it from circulation. | Quarterly burns only; the BGB page itself is closed to robots. |
| [x] | `euro-coin` (EURC) | no-schedule-published: - | 0 | https://www.circle.com/eurc | EURC is 100% backed by euro so that it’s always redeemable 1:1 for euro. | Stablecoin: issued and redeemed 1:1 against euro; no unlock schedule applies. |
| [x] | `gatechain-token` (GT) | no-schedule-published: - | 0 | https://www.gate.com/gt | GateToken (GT) On-Chain Burn for Q3 2026 | The page lists quarterly burns only; no release schedule. |
| [x] | `htx-dao` (HTX) | no-schedule-published: - | 0 | https://www.htxdao.com/en-us/contribute | Starting in Q3 2024, HTX DAO has achieved sufficient liquidity. Previously allocated liquidity pledges will be burned to enhance token stability and value. | Quarterly pledge-and-burn only; no release schedule on the page. |
| [x] | `just` (JST) | no-schedule-published: - | 0 | https://support.just.network/hc/en-us/articles/63549329069593-Announcement-Upgrade-to-the-JST-Buyback-Burn-Mechanism | 100% of revenue generated across all JUST ecosystem business lines will be continuously allocated to buying back JST tokens. | Buyback and burn only; docs.just.network is closed to robots and www.just.network/transparency is script-only. |
| [x] | `kucoin-shares` (KCS) | no-schedule-published: - | 0 | https://www.kucoin.com/blog/what-is-kucoin-token-and-how-does-it-work | KuCoin uses a portion of its net profit to buy back KCS and then burns the tokens, which permanently removes them from circulation. | https://www.kucoin.com/kcs is a loyalty page with no supply text. |
| [x] | `leo-token` (LEO) | no-schedule-published: - | 0 | https://www.bitfinex.com/wp-2019-05.pdf | LOCK-UP None. | The white paper states repurchase-and-burn commitments only; leo.bitfinex.com pages are script-only (no readable text). |
| [x] | `nexo` (NEXO) | no-schedule-published: - | 0 | https://nexo.com/buy-nexo-token | The NEXO Token plays a central role in unlocking exclusive benefits and optimizing the value users get from the Nexo platform. | https://nexo.com/nexo-token redirects here; no supply or release statement. |
| [x] | `okb` (OKB) | no-schedule-published: - | 0 | https://web3.okx.com/xlayer | OKB is X Layer’s native gas token, the key to the blockchain’s operations and governance | https://www.okx.com/okb redirects to this page; no supply or release statement on it. |
| [x] | `pancakeswap-token` (CAKE) | no-schedule-published: - | 0 | https://docs.pancake.xyz/protocol/cake-tokenomics | Pancake’s target is an annual deflation rate of at least ~4% per year and a total CAKE supply reduction of ~20% by 2030. | docs.pancakeswap.finance redirects to docs.pancake.xyz; emissions are managed per pool, no stated emission figure or unlock schedule. |
| [x] | `pepe` (PEPE) | no-schedule-published: - | 0 | https://www.pepe.vip/ | Launched stealth with no presale, zero taxes, LP burnt and contract renounced |  |
| [x] | `pi-network` (PI) | no-schedule-published: - | 0 | https://minepi.com/blog/mainnet-migrations-roadmap-and-tokenomics/ | The Effective Total Supply of Pi—the total Pi supply at the current time—proportions the allocations the same as the Maximum Supply. Since every allocation tracks the Migrated Mining Rewards of the community | Allocations release with community mining migrations, which run on no dated schedule ('regular, periodic migrations (e.g. monthly, quarterly etc. to be determined)'). |
| [x] | `pieverse` (PIEVERSE) | no-schedule-published: - | 0 | https://www.pieverse.io/whitepaper | Investors: 15% - Strategic investors with vesting schedule ... Team & Advisors: 20% - Core team and advisors with long-term vesting | Vesting is named but no terms, dates or amounts per period are published on the white paper or litepaper. |
| [ ] | `rain` (RAIN) | no-schedule-published: - | 0 | https://rain.one/get-rain | $RAIN is the native token of the Rain protocol, on Arbitrum. ... From every market's trading volume, 2.5% is used to buy back and burn $RAIN. | Owner to confirm the coin: identity.json has no markets for 'rain'; this entry assumes the CoinGecko id is the Rain prediction-market protocol (rain.one). Its help-center token page returns 404. |
| [x] | `sky` (SKY) | no-schedule-published: - | 0 | https://sky.money/blog/understanding-the-sky-token | SKY has a maximum supply cap of 23.46 billion tokens, and new emissions are permanently disabled. |  |
| [x] | `stellar` (XLM) | no-schedule-published: - | 0 | https://stellar.org/learn/lumens | Nearly 20 billion lumens are out in the open market, and the Stellar Development Foundation retains the other 30 billion or so to develop and promote the growth of the Stellar network, per its mandate. Those lumens will enter the public markets over the next few years. | No dated schedule for the SDF holdings; 'no more lumens will be created'. |
| [x] | `bitway` (BTW) | not-yet-researched: - | 0 | https://bitway.com/token | (not read) | bitway.com/token is script-only (no readable text); the only token document found is hosted by an exchange (feed-content.bithumb.com), not by the project, so it is not used. |
| [x] | `crypto-com-chain` (CRO) | not-yet-researched: - | 0 | https://cronos.com/about-cro/ | After a Day-1 catch-up burn of the vested amount, a keyless burn module would burn 1.25 billion CRO from the Strategic Reserve every month through 17 March 2030, 50 billion CRO in total. | Held for the vote: Proposal 38 (voting closes 17 December 2026, 18:25 UTC) would replace the Strategic Reserve vesting (ADR-008: '60 periods of 2,628,000 s' from 2025-03-18) with monthly burns and stop minting. Curate after the result. |
| [x] | `ether-fi` (ETHFI) | not-yet-researched: - | 0 | https://etherfi.gitbook.io/gov/ethfi-allocations | Core Contributors 21.47% ... This allocation will be vested over a 3-year schedule. Investors 33.74% ... This allocation will be vested over a 2-year schedule. There is a 1 year cliff for all vested ETHFI holders. | No start date for the cliff or the vesting is stated on the page, so no dated event can be written; docs.ether.fi is closed to robots. |
| [x] | `jupiter-exchange-solana` (JUP) | not-yet-researched: - | 0 | https://docs.jup.ag/user-docs/more/jup-token/tokenomics | All team members are on a standard vesting schedule: 1-year cliff followed by 3 years of linear vesting. | The page sends readers to 'the JUP unlock schedule on CoinMarketCap' (an aggregator, not usable) and states no team amount after the supply reduction; the initial allocation is in a co-founder's post, not on the docs page. |
| [x] | `kaspa` (KAS) | not-yet-researched: - | 0 | https://github.com/kaspanet/rusty-kaspa/blob/master/consensus/src/processes/coinbase.rs | Precomputed subsidy by month tables (for before and after the Crescendo hardfork) | The subsidy is a 426-entry month table in the node source; no project page states the current monthly or yearly figure in words (kaspa.org/lore and wiki.kaspa.org/en/tokenomics return script-only pages). Reading the current month needs the chain's DAA score. |
| [x] | `lighter` (LIT) | not-yet-researched: - | 0 | https://docs.lighter.xyz/about-lighter/lit-utility | Staking participants currently earn a fixed 6% APR through staking rewards. LIT is bought from 0xADbE1265C0df1B623A56d324De494Bcb8e8914Ff for these rewards. | The docs state no allocation or vesting. The team/investor terms ('1-year unlock and 3-year linear vesting', 26% team, 24% investor) appear only in posts on the project's X account, which this run did not read (x.com is closed to robots). |
| [x] | `mantle` (MNT) | not-yet-researched: - | 0 | https://docs.mantle.xyz/governance/parameters/tokenomics | (not read) | docs.mantle.xyz disallows robots; no other Mantle-controlled page with tokenomics was found. |
| [x] | `memecore` (M) | not-yet-researched: - | 0 | https://docs.memecore.com/memecore/token/token-allocation | Core Contributors \| 7.5% \| 100,000,000 M \| 6 mo \| 72 mo / 550,000,000 M ... Investors \| 6% \| - \| 6 mo \| 48 mo / 600,000,000 M | Cliff and vesting lengths per group are stated, but not the start date (TGE) they count from, and 'Token distribution is prone to changes at the discretion of the MemeCore.' Block rewards (5,000,000,000 M) have no stated rate. |
| [x] | `midnight-3` (NIGHT) | not-yet-researched: - | 0 | https://midnight.network/blog/state-of-the-network-december-2026 | (not read: HTTP 429) | midnight.network and midnight.gd answered HTTP 429 to every request in this run (refused, not retried). A search result for the December 2026 post says the Redemption thaw ended on 4 December 2026; treasury and Reserve releases still need a read. |
| [x] | `pearl-2` (PEARL) | not-yet-researched: - | 0 | - | (not read) | Project not identified: identity.json has no markets or lineage for pearl-2, and at least two projects use the name Pearl (Pearl Research Labs, a proof-of-useful-work L1; Pearl Exchange, a DEX). Needs the identity mapping first. |
| [x] | `pump-fun` (PUMP) | not-yet-researched: - | 0 | - | (no project page found) | Allocation and vesting terms were found only on third-party sites (filings, articles); no pump.fun-controlled page with them was found. |
| [x] | `pyth-network` (PYTH) | not-yet-researched: - | 0 | https://docs.pyth.network/pyth-token/pyth-distribution | the remaining supply (85%) are initially locked and locked tokens will unlock 6, 18, 30 and 42 months after the initial token launch. | The last unlock (42 months: May 2027) is stated, but the amount per unlock is only in the 'PYTH Lockup Schedule' chart; the text gives totals per allocation, not per unlock (as SUI and ONDO in B02). |
| [x] | `quant-network` (QNT) | not-yet-researched: - | 0 | https://quant.network/ | (no token statement found) | quant.network states nothing about QNT supply or releases; the supply facts found are in third-party filings and articles, which are not used. |
| [x] | `shiba-inu` (SHIB) | not-yet-researched: - | 0 | https://shib.io/tokens | (not read) | shib.io pages are script-only (no readable token text); docs.shib.io/docs/shib/tokenomics returns 404. |


## Part 1: watch hosts to add with the approved coins

Each host below is cited by a B03 entry. On approval, the hosts of the ticked coins join the `unlock-page-watch` row's `hosts` (as for B02, commit `c88d39c`); a host of an unticked coin is not added. Hosts already in the row are marked.

| Host | Cited by | Note |
|---|---|---|
| algorand.co | algorand |  |
| beldex.io | beldex |  |
| bitcoincash.org | bitcoin-cash |  |
| developers.polkadot.com | polkadot |  |
| docs.arbitrum.foundation | arbitrum |  |
| docs.asterdexcorp.com | aster-2 |  |
| docs.canton.network | canton-network |  |
| docs.cardano.org | cardano |  |
| docs.cosmos.network | cosmos |  |
| docs.dash.org | dash |  |
| docs.injective.network | injective-protocol |  |
| docs.internetcomputer.org | internet-computer |  |
| docs.mantle.xyz | mantle | robots.txt closes the cited page; the watcher would record robots-disallowed |
| docs.morpho.org | morpho |  |
| docs.pancake.xyz | pancakeswap-token |  |
| docs.polygon.technology | polygon-ecosystem-token |  |
| docs.stacks.co | blockstack |  |
| docs.worldlibertyfinancial.com | world-liberty-financial |  |
| docs.xdc.network | xdce-crowd-sale |  |
| ethereumclassic.org | ethereum-classic |  |
| filecoin.io | filecoin |  |
| github.com | bitcoin-cash, monero, render-token, zcash | already in the row |
| info.layerzero.foundation | layerzero |  |
| layerzero.foundation | layerzero |  |
| minepi.com | pi-network |  |
| nexo.com | nexo |  |
| rain.one | rain |  |
| sky.money | sky |  |
| stellar.org | stellar |  |
| support.just.network | just |  |
| venice.ai | venice-token |  |
| web3.okx.com | okb |  |
| world.org | worldcoin-wld |  |
| www.bitfinex.com | leo-token |  |
| www.bitget.com | bitget-token |  |
| www.canton.network | canton-network |  |
| www.circle.com | euro-coin |  |
| www.gate.com | gatechain-token |  |
| www.getmonero.org | monero |  |
| www.htxdao.com | htx-dao |  |
| www.kucoin.com | kucoin-shares |  |
| www.pepe.vip | pepe |  |
| www.pieverse.io | pieverse |  |
| zips.z.cash | zcash |  |

## Part 2: Snapshot spaces found through the projects' own pages

Method: for each universe coin, a page the project controls was read for a link to its Snapshot space (snapshot.org / snapshot.box). Only a linked space id is listed. Ticked rows go into `governance_spaces.json` as `verified` with the linking page as evidence (method `project-docs`, `project-site` or `governance-forum`, the loader's existing names), and join `headlines_json.SPACES` and the `snapshot-governance` tags of `headline_tag_rules.json` in the same commit (test-pinned equal). The three existing spaces (aave.eth, uniswapgovernance.eth, arbitrumfoundation.eth) stay as they are.

| Tick | Coin | Space id | Linking page (checked 2026-12-17) | Evidence method |
|---|---|---|---|---|
| [x] | `ethena` (ENA) | ethenagovernance.eth | https://docs.ethena.fi/protocol-overview/governance | project-docs |
| [x] | `ether-fi` (ETHFI) | etherfi-dao.eth | https://governance.ether.fi/t/ether-fi-governance-official-resources/2140 | governance-forum |
| [x] | `morpho` (MORPHO) | morpho.eth | https://docs.morpho.org/learn/governance/morpho-token/ | project-docs |
| [x] | `mantle` (MNT) | bitdao.eth | https://www.mantle.xyz/ | project-site |

Found without a usable row: `world-liberty-financial` links its Snapshot as the custom domain https://vote.worldlibertyfinancial.com (docs FAQ and governance page); the space id is not on a project page, so no row. `render-token` now votes through Nation (Solana) and used Snapshot only for the old ERC-20 token; no row. Pages read with no Snapshot link: aave.com, uniswap.org, arbitrum.foundation (existing rows kept), ethena.fi, ondo.foundation, docs.pancake.xyz (own voting UI), docs.shib.io (Doggy DAO), docs.lighter.xyz, docs.asterdexcorp.com, docs.jup.ag (own voting).

Paging: one request per space per run (`first: 50`, newest first), at most `share - 1` = 9 spaces per run against the `hub.snapshot.org` share of 10 requests per 60 s, rotating from a persisted cursor. With 3 spaces today, or 7 if all four rows are ticked, every space is read every run (burst 3 or 7 requests, cycle 300 s).

