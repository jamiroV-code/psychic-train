"""Prototype: bounded-span (anchor) clustering + PAVA spacing placement + displacement cap with radius schedule."""
import random, time

D = 30.0          # TARGET 28 + 2
CAP = D / 2       # 15 px
RADII = (26.0, 40.0, 60.0, 90.0)

def cluster(xs, r):
    out = []
    for x in xs:  # xs sorted
        if out and x - out[-1][0] <= r:
            out[-1][1] = x; out[-1][2] += 1
        else:
            out.append([x, x, 1])
    return [((a + b) / 2, a, b, n) for a, b, n in out]   # centre = span midpoint

def pava(c):
    # isotonic (nondecreasing) L2 fit, O(n)
    vals, wts, lens = [], [], []
    for v in c:
        vals.append(v); wts.append(1.0); lens.append(1)
        while len(vals) > 1 and vals[-2] > vals[-1]:
            w = wts[-2] + wts[-1]
            v2 = (vals[-2] * wts[-2] + vals[-1] * wts[-1]) / w
            l = lens[-2] + lens[-1]
            vals[-2:] = [v2]; wts[-2:] = [w]; lens[-2:] = [l]
    out = []
    for v, l in zip(vals, lens): out += [v] * l
    return out

def place(centres, W):
    n = len(centres)
    if n == 0: return []
    c = [x - i * D for i, x in enumerate(centres)]
    z = pava(c)
    lo, hi = D / 2, W - D / 2 - (n - 1) * D
    if hi < lo: return None                      # infeasible
    z = [min(hi, max(lo, v)) for v in z]
    return [v + i * D for i, v in enumerate(z)]

def layout(xs, W):
    for r in RADII:
        cl = cluster(xs, r)
        y = place([c[0] for c in cl], W)
        if y is not None and max(abs(a - b[0]) for a, b in zip(y, cl)) <= CAP + 1e-9:
            return r, cl, y
    return None, cl, y

random.seed(7)
fails = maxdisp = 0; worst_r = {}
t0 = time.perf_counter(); rows = 10000; pts = 0
for _ in range(rows):
    W = random.choice([320, 640, 960, 1400])
    n = random.choice([1, 2, 5, 20, 80, 220, 600])
    mode = random.random()
    if mode < 0.4: xs = sorted(random.uniform(0, W) for _ in range(n))
    elif mode < 0.8:  # bursty
        centres = [random.uniform(0, W) for _ in range(random.randint(1, 6))]
        xs = sorted(min(W, max(0, random.gauss(random.choice(centres), random.choice([3, 10, 40])))) for _ in range(n))
    else:  # chain 20 px apart (single-linkage worst case)
        s = random.uniform(0, 20); xs = [s + 20 * i for i in range(n) if s + 20 * i <= W]
    pts += len(xs)
    r, cl, y = layout(xs, W)
    worst_r[r] = worst_r.get(r, 0) + 1
    if r is None: fails += 1; continue
    assert sum(c[3] for c in cl) == len(xs)                          # every point in exactly one target
    assert all(y[i] - y[i - 1] >= D - 1e-6 for i in range(1, len(y)))  # no overlap
    assert all(D / 2 - 1e-6 <= v <= W - D / 2 + 1e-6 for v in y)      # inside the plot
    assert all(c[2] - c[1] <= r + 1e-9 for c in cl)                    # bounded span: no chaining
    maxdisp = max(maxdisp, max(abs(a - b[0]) for a, b in zip(y, cl)))
el = time.perf_counter() - t0
print(f"rows={rows} points={pts} fails={fails} max_displacement={maxdisp:.2f}px radius_used={dict(sorted((str(k), v) for k, v in worst_r.items()))} time={el:.2f}s")
# chain example from the research: marks 20 px apart over 960 px
xs = [10 + 20 * i for i in range(48)]
for r in RADII:
    cl = cluster(xs, r); y = place([c[0] for c in cl], 960)
    print("chain r=%g clusters=%d max_members=%d max_disp=%s" % (r, len(cl), max(c[3] for c in cl), None if y is None else round(max(abs(a-b[0]) for a,b in zip(y,cl)),2)))

# ---- block-local coarsening: re-cluster only targets whose displacement exceeds the cap ----
def pava_blocks(c):
    vals, wts, spans = [], [], []
    for i, v in enumerate(c):
        vals.append(v); wts.append(1.0); spans.append([i, i])
        while len(vals) > 1 and vals[-2] > vals[-1]:
            w = wts[-2] + wts[-1]; v2 = (vals[-2]*wts[-2] + vals[-1]*wts[-1]) / w
            sp = [spans[-2][0], spans[-1][1]]
            vals[-2:] = [v2]; wts[-2:] = [w]; spans[-2:] = [sp]
    return spans

def layout_local(xs, W, max_iter=8):
    # groups: list of (points, radius); start with one group at RADII[0]
    level = [0] * len(xs)          # radius level per point
    for it in range(max_iter):
        cl, i = [], 0               # cluster left to right, each cluster uses the radius level of its anchor point
        while i < len(xs):
            r = RADII[level[i]]; a = xs[i]; j = i
            while j + 1 < len(xs) and xs[j + 1] - a <= r and level[j + 1] == level[i]: j += 1
            cl.append(((a + xs[j]) / 2, a, xs[j], j - i + 1, i, j)); i = j + 1
        cen = [c[0] for c in cl]
        y = place(cen, W)
        if y is None:
            level = [min(len(RADII) - 1, l + 1) for l in level]; continue
        bad = [k for k in range(len(cl)) if abs(y[k] - cen[k]) > CAP + 1e-9]
        if not bad:
            return it + 1, cl, y
        c_ = [x - k * D for k, x in enumerate(cen)]
        for b0, b1 in pava_blocks(c_):
            if any(b0 <= k <= b1 for k in bad):
                for k in range(b0, b1 + 1):
                    for p in range(cl[k][4], cl[k][5] + 1): level[p] = min(len(RADII) - 1, level[p] + 1)
    return None, cl, y

random.seed(11); iters = {}; fails = 0; maxd = 0; n_targets_local = n_targets_global = 0
for _ in range(5000):
    W = random.choice([320, 640, 960, 1400]); n = random.choice([5, 20, 80, 220, 600])
    centres = [random.uniform(0, W) for _ in range(random.randint(1, 6))]
    xs = sorted(min(W, max(0, random.gauss(random.choice(centres), random.choice([3, 10, 40])))) for _ in range(n))
    it, cl, y = layout_local(xs, W)
    if it is None: fails += 1; continue
    iters[it] = iters.get(it, 0) + 1
    assert all(y[i] - y[i-1] >= D - 1e-6 for i in range(1, len(y)))
    assert sum(c[3] for c in cl) == len(xs)
    maxd = max(maxd, max(abs(a - b[0]) for a, b in zip(y, cl)))
    n_targets_local += len(cl); n_targets_global += len(layout(xs, W)[1])
print(f"block-local: rows=5000 fails={fails} iterations={dict(sorted(iters.items()))} max_disp={maxd:.2f}px targets local={n_targets_local} vs global={n_targets_global}")
