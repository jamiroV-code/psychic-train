import numpy as np
rng = np.random.default_rng(3)
n, L = 400, 60
b = np.cumsum(rng.normal(0, 0.02, n)) + 1.0
a = 0.8 * b + np.cumsum(rng.normal(0, 0.01, n)) + 0.3
def ols_fit(y, x):
    xm, ym = x.mean(), y.mean(); dx = x - xm
    beta = float((dx * (y - ym)).sum() / (dx * dx).sum()); return float(ym - beta * xm), beta
naive = []
for t in range(L - 1, n):
    ya, xb = a[t-L+1:t+1], b[t-L+1:t+1]
    _, beta = ols_fit(ya, xb); s = ya - beta * xb
    naive.append((s[-1] - s.mean()) / s.std(ddof=1))
# O(n) rolling moments
cs = lambda v: np.concatenate([[0.0], np.cumsum(v)])
Sa, Sb, Saa, Sbb, Sab = cs(a), cs(b), cs(a*a), cs(b*b), cs(a*b)
fast = []
for t in range(L - 1, n):
    i, j = t - L + 1, t + 1
    ma, mb = (Sa[j]-Sa[i])/L, (Sb[j]-Sb[i])/L
    vaa = ((Saa[j]-Saa[i]) - L*ma*ma)/(L-1); vbb = ((Sbb[j]-Sbb[i]) - L*mb*mb)/(L-1); vab = ((Sab[j]-Sab[i]) - L*ma*mb)/(L-1)
    beta = vab / vbb
    var_s = vaa - 2*beta*vab + beta*beta*vbb
    fast.append(((a[t] - beta*b[t]) - (ma - beta*mb)) / np.sqrt(var_s))
d = np.max(np.abs(np.array(naive) - np.array(fast)))
print(f"max |naive - rolling-moment| = {d:.2e} over {len(naive)} points; sample z[-1]={naive[-1]:.6f}")
