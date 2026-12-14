from tokcheck import L, cr
def s2l(c):
    c /= 255; return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def l2s(c):
    c = max(0, min(1, c)); v = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055; return round(v * 255)
def to_ok(h):
    h = h.lstrip("#"); r, g, b = (s2l(int(h[i:i+2], 16)) for i in (0, 2, 4))
    l = 0.4122214708*r + 0.5363325363*g + 0.0514459929*b; m = 0.2119034982*r + 0.6806995451*g + 0.1073969566*b; s = 0.0883024619*r + 0.2817188376*g + 0.6299787005*b
    l, m, s = l ** (1/3), m ** (1/3), s ** (1/3)
    return (0.2104542553*l + 0.7936177850*m - 0.0040720468*s, 1.9779984951*l - 2.4285922050*m + 0.4505937099*s, 0.0259040371*l + 0.7827717662*m - 0.8086757660*s)
def from_ok(L_, a, b):
    l = (L_ + 0.3963377774*a + 0.2158037573*b) ** 3; m = (L_ - 0.1055613458*a - 0.0638541728*b) ** 3; s = (L_ - 0.0894841775*a - 1.2914855480*b) ** 3
    r = 4.0767416621*l - 3.3077115913*m + 0.2309699292*s; g = -1.2684380046*l + 2.6097574011*m - 0.3413193965*s; bb = -0.0041960863*l - 0.7034186147*m + 1.7076147010*s
    return "#%02x%02x%02x" % (l2s(r), l2s(g), l2s(bb))
def ramp(a, b, n=5):
    A, B = to_ok(a), to_ok(b)
    return [from_ok(*(A[k] + (B[k] - A[k]) * i / (n - 1) for k in range(3))) for i in range(n)]
for name, bg, end in (("Paper", "#fffdf8", "#4a4138"), ("Dusk", "#1d1b18", "#d6cab9")):
    r = ramp(bg, end)
    print(name, r, "OKLab L:", [round(to_ok(x)[0], 3) for x in r], "adjacent CR:", [round(cr(r[i], r[i+1]), 2) for i in range(4)], "end vs bg:", round(cr(r[-1], bg), 2))
