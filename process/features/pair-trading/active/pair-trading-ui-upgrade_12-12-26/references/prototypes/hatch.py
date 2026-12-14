def lum(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def cr(a,b):
    la,lb=sorted([lum(a),lum(b)],reverse=True); return (la+0.05)/(lb+0.05)
paper=['#fffdf8','#cecac4','#a09a92','#736c63','#4a4138']; dusk=['#1d1b18','#45413b','#726c62','#a39a8c','#d6cab9']
for name,steps,ink,bg in (('Paper',paper,'#27211c','#fffdf8'),('Dusk',dusk,'#f6eee3','#1d1b18')):
    print(name,'ink-1 on steps:',[round(cr(ink,s),2) for s in steps],' bg on steps:',[round(cr(bg,s),2) for s in steps])
