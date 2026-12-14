def lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def L(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
def cr(a, b):
    la, lb = sorted((L(a), L(b)), reverse=True); return (la + 0.05) / (lb + 0.05)
P, D = "#fffdf8", "#1d1b18"
checks = [
 ("border-ui (3:1 needed)", "#8b7f70", P, "#8c8275", D),
 ("focus-ring", "#1a4f82", P, "#8ec8ff", D),
 ("ink-1 on surface", "#27211c", "#f6f1e7", "#f6eee3", "#26231f"),
 ("ink-3 on surface-alt", "#65594d", "#eee7d8", "#b8aa98", "#302c26"),
 ("long ink on long tint", "#2463a0", "#eef4fa", "#6db3f2", "#1b2836"),
 ("short ink on short tint", "#8a6000", "#fbf4e2", "#eab849", "#2f2718"),
 ("ink-1 on long tint", "#27211c", "#eef4fa", "#f6eee3", "#1b2836"),
 ("border-hair vs bg (decorative)", "#d8cfc0", P, "#3f3a33", D),
]
for name, a1, b1, a2, b2 in checks:
    print(f"{name:32s} Paper {cr(a1, b1):5.2f}  Dusk {cr(a2, b2):5.2f}")
# matrix scale: adjacent step contrast and text contrast on each step
ps = ["#fffdf8", "#f0ebe1", "#dcd3c5", "#b8ac9c", "#52483e"]; ds = ["#1d1b18", "#2b2823", "#3e3932", "#595147", "#c9bcae"]
print("matrix Paper steps L:", [round(L(x), 3) for x in ps], "adjacent CR:", [round(cr(ps[i], ps[i+1]), 2) for i in range(4)])
print("matrix Dusk  steps L:", [round(L(x), 3) for x in ds], "adjacent CR:", [round(cr(ds[i], ds[i+1]), 2) for i in range(4)])
print("ink-1 text on each Paper step:", [round(cr("#27211c", x), 2) for x in ps[:4]], "bg text on darkest:", round(cr("#fffdf8", ps[4]), 2))
print("ink-1 text on each Dusk step:", [round(cr("#f6eee3", x), 2) for x in ds[:4]], "bg text on lightest:", round(cr("#1d1b18", ds[4]), 2))
