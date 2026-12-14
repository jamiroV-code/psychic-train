"""PT-UI-0 token check (12-12-26): WCAG 2.x contrast of the section tokens, reusing the site tokens in
web/app/globals.css on main 545e24d. Paper first, Dusk second."""
import colorsys

def lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def lum(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

def cr(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def hue(h):
    h = h.lstrip("#"); r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return round(colorsys.rgb_to_hls(r, g, b)[0] * 360)

T = {  # name: (Paper, Dusk), values read from globals.css / pair-trading.css on main
    "an-bg": ("#fffdf8", "#1d1b18"), "sh-0": ("#f3eee5", "#24221f"), "sh-1": ("#f9f5ed", "#2d2a26"),
    "an-ink-1": ("#27211c", "#f6eee3"), "an-ink-2": ("#55483d", "#d7ccbe"), "an-ink-3": ("#65594d", "#b8aa98"),
    "ink-long": ("#2463a0", "#6db3f2"), "ink-short": ("#8a6000", "#eab849"),
    "control-rule": ("#7a6c5e", "#b0a08e"), "sh-rule-soft": ("#ded4c7", "#454039"), "focus": ("#27211c", "#f6eee3"),
    "tint-long": ("#eef4fa", "#1b2836"), "tint-short": ("#fbf4e2", "#2f2718"),
}
pairs = [
    ("an-ink-1", "an-bg", 4.5), ("an-ink-1", "sh-0", 4.5), ("an-ink-1", "sh-1", 4.5),
    ("an-ink-2", "an-bg", 4.5), ("an-ink-2", "sh-0", 4.5), ("an-ink-2", "sh-1", 4.5),
    ("an-ink-3", "an-bg", 4.5), ("an-ink-3", "sh-0", 4.5), ("an-ink-3", "sh-1", 4.5),
    ("ink-long", "an-bg", 4.5), ("ink-long", "sh-0", 4.5), ("ink-long", "tint-long", 4.5),
    ("ink-short", "an-bg", 4.5), ("ink-short", "sh-0", 4.5), ("ink-short", "tint-short", 4.5),
    ("an-ink-1", "tint-long", 4.5), ("an-ink-1", "tint-short", 4.5),
    ("control-rule", "an-bg", 3.0), ("control-rule", "sh-0", 3.0), ("control-rule", "sh-1", 3.0),
    ("focus", "an-bg", 3.0), ("focus", "sh-0", 3.0), ("focus", "sh-1", 3.0), ("focus", "tint-long", 3.0), ("focus", "tint-short", 3.0),
    ("sh-rule-soft", "an-bg", 0.0),
]
fails = 0
for fg, bg, need in pairs:
    p, d = cr(T[fg][0], T[bg][0]), cr(T[fg][1], T[bg][1])
    ok = p >= need and d >= need
    fails += not ok
    print(f"{fg:13s} on {bg:10s} {p:5.2f} / {d:5.2f}  need {need:.1f}  {'ok' if ok else 'FAIL'}")
print("hues (Paper/Dusk): long", hue(T['ink-long'][0]), hue(T['ink-long'][1]), "| proposed rev-2 focus ring",
      hue("#1a4f82"), hue("#8ec8ff"), "| focus", hue(T['focus'][0]), hue(T['focus'][1]))
print("fails:", fails)
