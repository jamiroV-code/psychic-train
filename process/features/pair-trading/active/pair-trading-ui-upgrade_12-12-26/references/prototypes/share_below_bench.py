import time, numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv
rng=np.random.default_rng(2)
coins=30; T=365+90
a_all=np.cumsum(rng.normal(0,0.03,(coins,T)),axis=1)
pairs=[(i,j) for i in range(coins) for j in range(i+1,coins)]
L=90
def z_hist(a,b,ols=True):
    A=swv(a,L); B=swv(b,L)            # (T-L+1, L) windows ending at t (same timing)
    ma=A.mean(1); mb=B.mean(1)
    Ac=A-ma[:,None]; Bc=B-mb[:,None]
    beta=(Ac*Bc).sum(1)/(Bc*Bc).sum(1) if ols else np.ones(len(ma))
    S=A-beta[:,None]*B
    ms=S.mean(1); sd=S.std(1,ddof=1)
    s_t=S[:,-1]
    return (s_t-ms)/sd
t=time.perf_counter()
out=[]
for i,j in pairs:
    z=z_hist(a_all[i],a_all[j])[-365:]
    out.append((z[:-1]<z[-1]).mean()+0.5*(z[:-1]==z[-1]).mean())
print('pairs',len(pairs),'cold share_below 1d L=90 ols: %.0f ms'%((time.perf_counter()-t)*1000))
