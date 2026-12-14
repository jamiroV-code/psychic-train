import gzip, os, re, sys, json
root = sys.argv[1]; label = sys.argv[2]
files = {}
for dp, _, fs in os.walk(root):
    for f in fs:
        if f.endswith(('.js', '.mjs')):
            p = os.path.join(dp, f); b = open(p, 'rb').read()
            files[os.path.relpath(p, root)] = (len(b), len(gzip.compress(b, 9)))
# static import graph from the entry
def static_imports(rel):
    src = open(os.path.join(root, rel), encoding='utf-8').read()
    out = set()
    for m in re.finditer(r'(?:^|[;\n])\s*import\s*(?:[^"\'();]*?from\s*)?["\'](\./[^"\']+|\.\./[^"\']+)["\']', src):
        tgt = os.path.normpath(os.path.join(os.path.dirname(rel), m.group(1)))
        out.add(tgt)
    for m in re.finditer(r'export\s*\*?\s*(?:\{[^}]*\})?\s*from\s*["\'](\./[^"\']+)["\']', src):
        out.add(os.path.normpath(os.path.join(os.path.dirname(rel), m.group(1))))
    return out
seen, stack = set(), ['spread-chart.js']
while stack:
    r = stack.pop()
    if r in seen or r not in files: continue
    seen.add(r); stack.extend(static_imports(r))
init_raw = sum(files[r][0] for r in seen); init_gz = sum(files[r][1] for r in seen)
tot_raw = sum(v[0] for v in files.values()); tot_gz = sum(v[1] for v in files.values())
print(json.dumps({"label": label, "initial_files": len(seen), "initial_raw": init_raw, "initial_gzip": init_gz,
                  "all_files": len(files), "all_raw": tot_raw, "all_gzip": tot_gz}))
