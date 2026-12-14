import time, numpy as np, orjson
from pydantic import BaseModel, TypeAdapter
n=20000
rng=np.random.default_rng(1)
start=np.sort(rng.integers(1_600_000_000_000,1_800_000_000_000,n)).astype(np.int64)
end=start+rng.integers(0,10**9,n); known=start-rng.integers(0,10**9,n)
kind=rng.integers(0,8,n).astype(np.int64); row=rng.integers(0,80,n).astype(np.int64)
prec=rng.integers(0,4,n).astype(np.int64); basis=rng.integers(0,8,n).astype(np.int64); flags=rng.integers(0,64,n).astype(np.int64)
scale=rng.random(n); scale[::7]=np.nan; size=rng.random(n)*10; size[::5]=np.nan
ids=[f"unlock:arb:{i:06d}" for i in range(n)]
class Stubs(BaseModel):
    id: list[str]; kind: list[int]; row: list[int]; start_ms: list[int]; end_ms: list[int|None]; known_ms: list[int]
    prec: list[int]; basis: list[int]; scale: list[float|None]; size_pct: list[float|None]; flags: list[int]
TA=TypeAdapter(Stubs)
def nn(a): 
    l=a.tolist(); return [None if x!=x else x for x in l]
def pyd():
    s=Stubs.model_construct(id=ids,kind=kind.tolist(),row=row.tolist(),start_ms=start.tolist(),end_ms=end.tolist(),known_ms=known.tolist(),
      prec=prec.tolist(),basis=basis.tolist(),scale=nn(scale),size_pct=nn(size),flags=flags.tolist())
    return TA.dump_json(s)
def orj():
    return orjson.dumps({"id":ids,"kind":kind,"row":row,"start_ms":start,"end_ms":end,"known_ms":known,"prec":prec,"basis":basis,
       "scale":scale,"size_pct":size,"flags":flags}, option=orjson.OPT_SERIALIZE_NUMPY)
for f in (pyd,orj):
    f(); ts=[]
    for _ in range(30):
        t=time.perf_counter(); b=f(); ts.append((time.perf_counter()-t)*1000)
    ts.sort(); print(f.__name__, 'p50 %.2f ms p95 %.2f ms bytes %d'%(ts[15],ts[28],len(b)))
print(orjson.dumps(np.array([1.0,np.nan,np.inf]),option=orjson.OPT_SERIALIZE_NUMPY))
print(orjson.dumps(np.array([1700000000000.0]),option=orjson.OPT_SERIALIZE_NUMPY))
try: print(orjson.dumps(np.array([1,2])[::2],option=orjson.OPT_SERIALIZE_NUMPY))
except Exception as e: print('noncontig:',type(e).__name__, e)
