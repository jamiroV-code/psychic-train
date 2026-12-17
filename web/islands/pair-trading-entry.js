import { mount, unmount } from "svelte";
import PairTradingScreen from "./pair-trading-screen.svelte";
import PairTradingCoMovement from "./pair-trading-co-movement.svelte";
import PairTradingRatio from "./pair-trading-ratio.svelte";
import { createLiveProps } from "./live-props.svelte.js";

/**
 * The Pair Trading island boundary (PT-UI-4 Step 14, QU-7, UI-69): its own library entry, built next to
 * `spread-chart.js` as `public/islands/pair-trading.js` and loaded by `loadPairTradingIslands()`, so the other island
 * pages never fetch a Pair Trading chunk and Pair Trading never fetches the other islands. Same seam as `entry.js`:
 * React owns the DOM node, passes plain data in and gets a disposer, `update` and `setCursor` back.
 */

/** Pair Trading Screen (Phase 03): percent return since the anchor, one line per coin. Updated in place. The handle's
 *  `setCursor` and the `onCursor` prop are the cursor contract (UI spec 6.3): no prop update per pointer move. */
const PAIR_TRADING_SCREEN_KEYS = ["times", "series", "lo", "hi", "top", "bottom", "height", "summary", "dataSeries", "format", "axisFormat", "tick", "labels", "onCursor"];

export function mountPairTradingScreen(target, props) {
  const live = createLiveProps(props, PAIR_TRADING_SCREEN_KEYS);
  const app = mount(PairTradingScreen, { target, props: live.props });
  return Object.assign(() => unmount(app), { update: (next) => live.set(next), setCursor: (ms) => app.setCursor(ms) });
}

/** Pair Trading co-movement scatter (Phase 03): one dot per coin, brushing reported to the page. Updated in place. */
const PAIR_TRADING_CO_MOVEMENT_KEYS = ["dots", "height", "summary", "onBrush", "brush", "format", "formatVol"];

export function mountPairTradingCoMovement(target, props) {
  const live = createLiveProps(props, PAIR_TRADING_CO_MOVEMENT_KEYS);
  const app = mount(PairTradingCoMovement, { target, props: live.props });
  return Object.assign(() => unmount(app), { update: (next) => live.set(next), setCursor: (ms) => app.setCursor(ms) });
}

/** Pair Trading ratio (Phase 04): the ratio with gap bands at real width; main chart and 48-hour inset. Updated in place. */
const PAIR_TRADING_RATIO_KEYS = ["points", "lo", "hi", "left", "right", "bands", "anchor", "height", "summary", "geometry", "ylabel", "tick", "testid", "onCursor"];

export function mountPairTradingRatio(target, props) {
  const live = createLiveProps(props, PAIR_TRADING_RATIO_KEYS);
  const app = mount(PairTradingRatio, { target, props: live.props });
  return Object.assign(() => unmount(app), { update: (next) => live.set(next), setCursor: (ms) => app.setCursor(ms) });
}
