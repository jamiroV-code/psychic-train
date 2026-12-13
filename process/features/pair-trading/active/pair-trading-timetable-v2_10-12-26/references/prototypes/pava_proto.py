"""Prototype (revision 2.1): bounded-span clustering + unconstrained PAVA placement + 15 px displacement cap,
with block-local coarsening that lets neighbouring points at different radius levels merge.

Runs over the LOADED range (visible window +/- one width = 3W), so no viewport bounds are applied: an off-screen
target is never pushed into the viewport and a dense row is never infeasible.
"""
import random, time, statistics

D = 30.0                 # target 28 px + 2 px gap
CAP = D / 2              # 15 px hard displacement cap
RADII = (26.0, 40.0, 60.0)   # 60 = 2D is the ceiling: proof in spec 9.4 step 4
TOP = len(RADII) - 1


def pava_blocks(c):
    """Isotonic (non-decreasing) least-squares fit of c, O(n). Returns (fitted values, blocks as [i0, i1])."""
    vals, wts, spans = [], [], []
    for i, v in enumerate(c):
        vals.append(v); wts.append(1.0); spans.append([i, i])
        while len(vals) > 1 and vals[-2] > vals[-1]:
            w = wts[-2] + wts[-1]
            v2 = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / w
            sp = [spans[-2][0], spans[-1][1]]
            vals[-2:] = [v2]; wts[-2:] = [w]; spans[-2:] = [sp]
    z = []
    for v, (a, b) in zip(vals, spans):
        z += [v] * (b - a + 1)
    return z, spans


def place(centres):
    """min sum (y_i - x_i)^2  s.t.  y_i - y_{i-1} >= D, no bounds. z_i = y_i - i*D is isotonic regression of c."""
    c = [x - i * D for i, x in enumerate(centres)]
    z, blocks = pava_blocks(c)
    return [v + i * D for i, v in enumerate(z)], blocks


def cluster(xs, level):
    """Greedy bounded-span clustering, left to right. A cluster's radius is the largest level radius among its
    members; a point joins when it is within max(cluster radius, its own radius) of the anchor. Span <= radius."""
    out, i, n = [], 0, len(xs)
    while i < n:
        a = xs[i]; rc = RADII[level[i]]; j = i
        while j + 1 < n:
            r_next = max(rc, RADII[level[j + 1]])
            if xs[j + 1] - a <= r_next:
                j += 1; rc = r_next
            else:
                break
        out.append(((a + xs[j]) / 2, a, xs[j], j - i + 1, i, j, rc))
        i = j + 1
    return out


def layout(xs, max_rounds=12):
    level = [0] * len(xs)
    for rnd in range(1, max_rounds + 1):
        cl = cluster(xs, level)
        cen = [c[0] for c in cl]
        y, blocks = place(cen)
        bad = [k for k in range(len(cl)) if abs(y[k] - cen[k]) > CAP + 1e-9]
        if not bad:
            return rnd, cl, y
        badset = set(bad)
        raised = False
        for b0, b1 in blocks:
            if any(k in badset for k in range(b0, b1 + 1)):
                for k in range(b0, b1 + 1):
                    for p in range(cl[k][4], cl[k][5] + 1):
                        if level[p] < TOP:
                            level[p] += 1; raised = True
        assert raised, "a violating block made only of top-level points contradicts the proof"
    return None, cl, y


def layout_whole_row(xs):
    """Comparison: coarsen the whole row together."""
    for lv in range(TOP + 1):
        cl = cluster(xs, [lv] * len(xs))
        cen = [c[0] for c in cl]
        y, _ = place(cen)
        if max(abs(a - b) for a, b in zip(y, cen)) <= CAP + 1e-9:
            return lv, cl, y
    return None, cl, y


def gen(W, lo, hi, n_per_w, mode, rng):
    span = hi - lo; n = max(1, round(n_per_w * span / W))
    if mode == "uniform":
        xs = [rng.uniform(lo, hi) for _ in range(n)]
    elif mode == "bursty":
        cs = [rng.uniform(lo, hi) for _ in range(rng.randint(1, 6) * max(1, round(span / W)))]
        sd = rng.choice([3, 10, 40])
        xs = [min(hi, max(lo, rng.gauss(rng.choice(cs), sd))) for _ in range(n)]
    else:  # chain 20 px apart: the single-linkage worst case from the research
        s = lo + rng.uniform(0, 20); xs = [s + 20 * i for i in range(int(span / 20) + 1) if s + 20 * i <= hi]
    return sorted(xs)


def check(xs, rnd, cl, y):
    assert rnd is not None
    assert sum(c[3] for c in cl) == len(xs)                                    # each point in exactly one target
    assert all(y[i] - y[i - 1] >= D - 1e-6 for i in range(1, len(y)))         # no overlap
    assert all(c[2] - c[1] <= c[6] + 1e-9 for c in cl)                         # bounded span
    return max(abs(a - c[0]) for a, c in zip(y, cl))


if __name__ == "__main__":
    rng = random.Random(7)
    rows, pts, maxd, rounds, top_r, ticks, tgt_local, tgt_whole = 10000, 0, 0.0, {}, {}, 0, 0, 0
    modes = {"uniform": 0, "bursty": 0, "chain": 0}
    t = time.perf_counter(); tl = 0.0
    for _ in range(rows):
        W = rng.choice([320, 640, 960, 1400])
        n_per_w = rng.choice([1, 2, 5, 20, 80, 220, 600])
        m = rng.random(); mode = "uniform" if m < 0.4 else "bursty" if m < 0.8 else "chain"
        modes[mode] += 1
        xs = gen(W, -W, 2 * W, n_per_w, mode, rng)                              # loaded range = 3W
        pts += len(xs)
        t1 = time.perf_counter(); rnd, cl, y = layout(xs); tl += time.perf_counter() - t1
        d = check(xs, rnd, cl, y)
        maxd = max(maxd, d)
        rounds[rnd] = rounds.get(rnd, 0) + 1
        r = max(c[6] for c in cl); top_r[r] = top_r.get(r, 0) + 1
        ticks += sum(1 for a, c in zip(y, cl) if abs(a - c[0]) > 1)
        tgt_local += len(cl); tgt_whole += len(layout_whole_row(xs)[1])
    el = time.perf_counter() - t
    print(f"rows={rows} modes={modes} points={pts} fails=0 overlaps=0 max_displacement={maxd:.2f}px")
    print(f"rounds={dict(sorted(rounds.items()))} largest_radius_per_row={dict(sorted((int(k), v) for k, v in top_r.items()))}")
    print(f"targets block-local={tgt_local} whole-row={tgt_whole} (+{100 * (tgt_local / tgt_whole - 1):.1f}%) "
          f"leader_ticks={ticks} layout_time={tl:.2f}s total={el:.2f}s")

    # research chain case: 48 marks 20 px apart over 960 px
    xs = [10 + 20 * i for i in range(48)]
    rnd, cl, y = layout(xs)
    print(f"chain 48x20px: rounds={rnd} targets={len(cl)} max_members={max(c[3] for c in cl)} "
          f"max_disp={max(abs(a - c[0]) for a, c in zip(y, cl)):.2f}")

    # cross-level merge regression: old rule (same level only) left two targets 1 px apart at different levels
    xs = [0.0, 1.0]; level = [1, 0]
    cl = cluster(xs, level)
    print(f"cross-level: points 0 px (level 1) and 1 px (level 0) -> {len(cl)} target(s)")

    # pan stability when a tile loads: compare the visible window [0, W] with loaded [-W, 2W] vs [-2W, 2W]
    rng = random.Random(23); changed = {"uniform": [0, 0], "bursty": [0, 0], "chain": [0, 0]}; moved_px = []
    for _ in range(5000):
        W = rng.choice([320, 640, 960, 1400]); n_per_w = rng.choice([1, 2, 5, 20, 80, 220, 600])
        m = rng.random(); mode = "uniform" if m < 0.4 else "bursty" if m < 0.8 else "chain"
        xs = gen(W, -2 * W, 2 * W, n_per_w, mode, rng)
        a = [x for x in xs if x >= -W]
        _, ca, ya = layout(a); _, cb, yb = layout(xs)
        def vis(cl, y):
            return {(c[1], c[2], c[3]): yy for c, yy in zip(cl, y) if c[1] >= 0 and c[2] <= W}
        va, vb = vis(ca, ya), vis(cb, yb)
        diff = set(va) != set(vb) or any(abs(va[k] - vb[k]) > 0.5 for k in va)
        changed[mode][0] += diff; changed[mode][1] += 1
        if diff:
            moved_px.append(max([abs(va[k] - vb[k]) for k in va if k in vb] or [0]))
    print("pan stability (visible targets that change when the next tile loads):",
          {k: f"{v[0]}/{v[1]}" for k, v in changed.items()},
          f"max shift of a kept target {max(moved_px or [0]):.1f}px")
