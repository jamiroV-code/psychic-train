# Check of Gemini voice lists (17-12-26)

Checked every YouTube id against the channel's public RSS feed (id resolves, last upload, uploads in the last 30 days).

## YouTube: 17 pass (need 20 to switch on)
Pass (>= 4 uploads in 30 days): Coin Bureau, Benjamin Cowen, Altcoin Daily, Paul Barron Network, VirtualBacon, Lark Davis, DataDash (9), Bankless, Cointelegraph, CoinDesk, Thinking Crypto, The Defiant (9), Unchained, What Bitcoin Did (10), InvestAnswers, Stephan Livera (11), UCOJMIJ2lK5zuBFs8b6zgMMA (real name "블록체인투데이" / Blockchain Today, not "CoinTheView"; Korean, active).

Fail (inactive):
- Taiki Maeda: last upload 12-11-26, 0 in 30 days
- 0xResearch: last 04-11-26
- glassnode: last 26-06-26
- CHECKONCHAIN: feed empty
- Dynamo DeFi: last 19-03-26

## Farcaster: 1 (need 10)
Only /crypto. Neynar: Gemini cites the pricing page listing /v2/farcaster/feed/channels on the Free plan at 4 credits a call (10M credits/month). Still to confirm with one live call once a Neynar key is set.

## Format
Gemini's JSON uses a "channels" array; the repo needs an "entries" dict keyed by id, with proposal_id and decided_at added at approval. I convert it; no action for the owner.

## Follow-up prompt for Gemini (paste as a reply in the same chat)
"Thanks. Five of your YouTube channels are inactive (Taiki Maeda, 0xResearch, glassnode, CHECKONCHAIN, Dynamo DeFi: no upload in the last 30 days), so please drop them. Add 15 to 25 more YouTube channels with at least 4 uploads in the last 30 days, verified UC... ids, same rules and caps, focusing on the gaps: memecoin and retail traders, Solana/Base/DeFi analysts, altcoin technical analysis, and up to 6 Asia desks (Korean, Japanese, Chinese, Vietnamese, Turkish). Do not repeat channels already listed or excluded.
For Farcaster, list 12 to 18 channel ids (as in farcaster.xyz/~/channel/<id>) where many different users post about tokens and markets, e.g. trading, base, solana, defi, memecoins, airdrops, ethereum, bitcoin, onchain, founders-style channels only if token talk is common. For each give follower count and an example of a cast from the last 7 days. Mark 2 or 3 most active as canary. Exclude official project, token and vendor channels. Same JSON as before but as an 'entries' object keyed by id."
