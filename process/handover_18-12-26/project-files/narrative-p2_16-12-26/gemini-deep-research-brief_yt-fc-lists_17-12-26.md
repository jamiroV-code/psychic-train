# Deep research brief: YouTube and Farcaster crypto voice lists

## Goal
Build two curated lists of crypto **voices** whose daily output a personal market tracker will count. The tracker counts, per coin per day, how many distinct listed channels mentioned that coin in a video title or description (YouTube), or in a cast (Farcaster channel feeds). It measures breadth of independent attention, not sentiment, and it never shows a verdict. The lists matter more than anything else here: a list full of shills, bots, official project accounts, or dead channels makes the data worthless.

## Output 1: YouTube channels (target 50 to 80, hard max 80; minimum 20 needed to switch on)
For each channel give:
- `channel_id`: the real `UC...` id (24 chars, starts with `UC`). Verify it; a handle (@name) alone is not enough.
- `label`: display name (max 60 chars).
- `kind`: exactly one of `news-wire`, `research`, `onchain`, `trader`, `defi`, `memecoin`, `airdrop`, `ecosystem-community`, `asia-desk`, `aggregator`.
- `niche`: 2 to 40 chars, lowercase letters, digits, spaces, hyphens only (e.g. `macro and bitcoin`, `altcoin trading`).
- `subscribers` (approx.), `uploads_last_30d` (count), `last_upload_date`, `language`.
- `why`: one line on why this voice is independent and useful.
- `canary`: true for exactly 2 or 3 channels that are large, reliable and post almost every day.

Caps by kind: at most 5 `news-wire`, at most 20 `aggregator`, at most 20 of any other kind.

## Output 2: Farcaster channels (target 15 to 20, hard max 20; minimum 10 needed to switch on)
Farcaster **channels** (the `/channel` feeds, e.g. warpcast.com/~/channel/<id>), not individual users. For each give:
- `channel_id`: lowercase id as in the URL (2 to 40 chars, a-z 0-9 _ -).
- `label`, `kind`, `niche` (same rules as above), approx. followers, casts per day (rough), `why`.
- `canary`: true for exactly 2 or 3 of the most active channels.

## Selection rules (hard)
1. **Independent voices only.** Refuse official channels of a token project, foundation, L1/L2, protocol, or exchange (they always mention their own coin; that is marketing, not attention). List refused big names in an "Excluded" table with the reason.
2. **Active:** at least 4 uploads (YouTube) in the last 30 days; Farcaster channel with casts most days in the last 2 weeks.
3. **Crypto-market focused:** the channel talks about many coins or the market, not one coin only. Single-coin fan channels are refused, except Bitcoin/Ethereum-only research of high quality (max 5).
4. **No paid-promotion mills:** skip channels known for undisclosed paid token promotions, giveaway scams, "100x gem" spam, or AI-generated voice-over farms. Say what evidence you used.
5. **English first**, then add up to 10 non-English channels (Asia desks: Korean, Japanese, Chinese, Vietnamese, Turkish) if strong, marked by `language`.
6. **Mix:** cover macro/bitcoin, altcoin traders, DeFi, on-chain analysts, memecoin/retail-attention channels, research desks, and news. Retail-heavy channels are wanted: they are where early attention shows up. Just keep them independent and not scammy.
7. No duplicates (one channel per creator; a creator's clips/second channel counts as the same voice).

## Also answer (short)
- Neynar (Farcaster API): can the **free** plan read `/v2/farcaster/feed/channels?channel_ids=...`? Quote the pricing/docs page and date. If it is paid-only, say so clearly.
- Any YouTube channels that moved, were renamed, or were banned in the last 6 months that people still cite.

## Output format
Return two markdown tables (YouTube, Farcaster) with the fields above, then the Excluded table, then the Neynar answer, then sources. Also return two JSON blocks shaped exactly like this, so they can be pasted into the repo:

```json
{"schema": "llm-approved-youtube-channels-v1", "entries": {
  "UCxxxxxxxxxxxxxxxxxxxxxx": {"label": "Name", "kind": "trader", "niche": "altcoin trading", "terms_host": "youtube.com", "canary": true}
}}
```
```json
{"schema": "llm-approved-farcaster-channels-v1", "entries": {
  "channelid": {"label": "Name", "kind": "defi", "niche": "defi builders", "terms_host": "neynar.com"}
}}
```
`terms_host` is always `youtube.com` for YouTube and `neynar.com` for Farcaster. Leave out `canary` when it is false. Do not add any other keys.
