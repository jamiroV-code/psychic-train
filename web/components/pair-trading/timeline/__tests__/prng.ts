// Seeded pseudo-random numbers for the property tests (no dependency): mulberry32 and helpers in the shape of the
// placement prototype's generator (`pava_proto.py` `gen`).

export interface Rng {
  next: () => number;                     // [0, 1)
  uniform: (lo: number, hi: number) => number;
  int: (lo: number, hi: number) => number; // inclusive
  pick: <T>(xs: readonly T[]) => T;
  gauss: (mu: number, sd: number) => number;
}

export function rng(seed: number): Rng {
  let a = seed >>> 0;
  const next = () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const r: Rng = {
    next,
    uniform: (lo, hi) => lo + (hi - lo) * next(),
    int: (lo, hi) => lo + Math.floor(next() * (hi - lo + 1)),
    pick: (xs) => xs[Math.floor(next() * xs.length)],
    gauss: (mu, sd) => mu + sd * Math.sqrt(-2 * Math.log(1 - next())) * Math.cos(2 * Math.PI * next()),
  };
  return r;
}

export type Mode = "uniform" | "bursty" | "chain";

/** Sorted points over [lo, hi]: uniform, bursty (Gaussian bursts round a few centres) or a 20 px chain. */
export function gen(r: Rng, W: number, lo: number, hi: number, perW: number, mode: Mode): number[] {
  const span = hi - lo;
  const n = Math.max(1, Math.round((perW * span) / W));
  let xs: number[];
  if (mode === "uniform") {
    xs = Array.from({ length: n }, () => r.uniform(lo, hi));
  } else if (mode === "bursty") {
    const cs = Array.from({ length: r.int(1, 6) * Math.max(1, Math.round(span / W)) }, () => r.uniform(lo, hi));
    const sd = r.pick([3, 10, 40]);
    xs = Array.from({ length: n }, () => Math.min(hi, Math.max(lo, r.gauss(r.pick(cs), sd))));
  } else {
    const s = lo + r.uniform(0, 20);
    xs = [];
    for (let x = s; x <= hi; x += 20) xs.push(x);
  }
  return xs.sort((a, b) => a - b);
}

export function modeOf(r: Rng): Mode {
  const m = r.next();
  return m < 0.4 ? "uniform" : m < 0.8 ? "bursty" : "chain";
}
