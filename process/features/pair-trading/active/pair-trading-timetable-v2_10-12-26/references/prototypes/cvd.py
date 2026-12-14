# Machado et al. 2009 full-severity CVD simulation in linear RGB; Euclidean distance in sRGB [0,1].
M = {
 'protan':[[0.152286,1.052583,-0.204868],[0.114503,0.786281,0.099216],[-0.003882,-0.048116,1.051998]],
 'deutan':[[0.367322,0.860646,-0.227968],[0.280085,0.672501,0.047413],[-0.011820,0.042940,0.968881]],
 'tritan':[[1.255528,-0.076749,-0.178779],[-0.078411,0.930809,0.147602],[0.004733,0.691367,0.303900]],
}
def s2l(c): return c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4
def l2s(c):
    c=min(1,max(0,c)); return 12.92*c if c<=0.0031308 else 1.055*c**(1/2.4)-0.055
def rgb(h): h=h.lstrip('#'); return [int(h[i:i+2],16)/255 for i in (0,2,4)]
def sim(h,m):
    l=[s2l(c) for c in rgb(h)]; o=[sum(m[i][j]*l[j] for j in range(3)) for i in range(3)]; return [l2s(c) for c in o]
def d(a,b): return sum((x-y)**2 for x,y in zip(a,b))**0.5
pairs={'Paper':{'long':'#2463a0','short':'#8a6000','both':'#514391'},'Dusk':{'long':'#6db3f2','short':'#eab849','both':'#a598f2'}}
for th,p in pairs.items():
    for a,b in (('long','short'),('long','both'),('short','both')):
        print(th, f"{a}-{b}", 'normal %.3f'%d(rgb(p[a]),rgb(p[b])), ' '.join(f"{k} %.3f"%d(sim(p[a],m),sim(p[b],m)) for k,m in M.items()))
