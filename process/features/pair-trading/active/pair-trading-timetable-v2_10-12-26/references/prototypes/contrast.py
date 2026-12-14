def lin(c):
    c=c/255
    return c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
def L(h):
    h=h.lstrip('#'); r,g,b=[int(h[i:i+2],16) for i in (0,2,4)]
    return 0.2126*lin(r)+0.7152*lin(g)+0.0722*lin(b)
def cr(a,b):
    la,lb=L(a),L(b); hi,lo=max(la,lb),min(la,lb); return (hi+0.05)/(lo+0.05)
paper={'series-1 (long)':'#2463a0','series-7 (short)':'#8a6000','series-4 (both)':'#514391','series-3 (gov)':'#247452','series-5 (supply)':'#a34971','an-axis (gap)':'#857361','ink-3':'#65594d','an-ink-1':'#27211c','an-grid':'#ded5c8'}
dusk={'series-1 (long)':'#6db3f2','series-7 (short)':'#eab849','series-4 (both)':'#a598f2','series-3 (gov)':'#59cc96','series-5 (supply)':'#f08db8','an-axis (gap)':'#9d9284','an-ink-3':'#b8aa98','an-ink-1':'#f6eee3','an-grid':'#332e29'}
for name,ground,toks in (('Paper','#fffdf8',paper),('Dusk','#1d1b18',dusk)):
    print(name, ground)
    for k,v in toks.items(): print(f"  {k:18s} {v} {cr(v,ground):5.2f}:1")
