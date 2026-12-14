#!/usr/bin/env python3
"""Evidence retention of ablation step 2 (comments removed + verified library collapse)
against AnchorSlice (slice_r1, forced) on SmartBugs-curated and DAppSCAN-source.

Step 2 keeps every line outside a verified library unit, so it loses a labelled line
only when that line sits inside library code identical to an OpenZeppelin release.

    python3 revision_step2_retention.py
"""
import glob, json, os, re
from collections import defaultdict
import slice_r1 as S
from revision_dappscan_retention import SWC2DASP, lines_of, ROOT as DROOT
from revision_smartbugs_retention import MAP, ROOT as SROOT

HERE = os.path.dirname(os.path.abspath(__file__))


def views(src):
    r = S.slice_source(src)
    L = r['lines']
    starts = {a for a, _b, _n, isb in r['spans'] if isb}
    step2 = {k for k in range(len(L)) if k not in r['collapsed'] and k not in starts}
    ours = set(r['header']) | set(r.get('context', []))
    for a, b, _t, fs in r['blocks']:
        ours.update(range(a, b + 1)); ours.add(fs)
    lib = sum(1 for k in r['collapsed'] if L[k].strip())
    code = sum(1 for l in L if l.strip())
    return L, step2, ours, len(src), len(S.render(src, '')), lib, code


def smartbugs():
    rows = []
    for e in json.load(open(os.path.join(SROOT, 'vulnerabilities.json'))):
        L, s2, ours, *_ = views(open(os.path.join(SROOT, e['path']), errors='ignore').read())
        for v in e['vulnerabilities']:
            cat = MAP.get(v['category'])
            if cat:
                for ln in v['lines']:
                    rows.append((cat, (ln - 1) in s2, (ln - 1) in ours))
    return rows


def dappscan():
    rows, cache = [], {}
    for jf in sorted(glob.glob(os.path.join(DROOT, 'DAppSCAN-source', 'SWCsource', '**', '*.json'), recursive=True)):
        try:
            j = json.load(open(jf, errors='ignore'))
        except Exception:
            continue
        sol = os.path.join(DROOT, j.get('filePath', ''))
        if not os.path.isfile(sol):
            continue
        if sol not in cache:
            cache[sol] = views(open(sol, errors='ignore').read())
        L, s2, ours = cache[sol][:3]
        for w in j.get('SWCs', []):
            m = re.search(r'SWC-(\d+)', w.get('category', ''))
            cat = SWC2DASP.get(m.group(1)) if m else None
            if not cat:
                continue
            code = [n for n in lines_of(w.get('lineNumber', '')) if 1 <= n <= len(L) and L[n - 1].strip()]
            if code:
                rows.append((cat, any(n - 1 in s2 for n in code), any(n - 1 in ours for n in code)))
    return rows


def report(name, rows):
    n = len(rows)
    a = sum(r[1] for r in rows); b = sum(r[2] for r in rows)
    print(f'\n{name}: {n} labelled findings')
    print(f'  step 2 (comments + libraries) keeps {a}/{n} = {a/n:.3f}, loses {n-a}')
    print(f'  AnchorSlice                    keeps {b}/{n} = {b/n:.3f}, loses {n-b}')
    print(f'  lost by AnchorSlice but kept by step 2: {sum(1 for r in rows if r[1] and not r[2])}')
    print(f'  lost by step 2 but kept by AnchorSlice: {sum(1 for r in rows if r[2] and not r[1])}')
    by = defaultdict(lambda: [0, 0, 0])
    for c, x, y in rows:
        by[c][0] += 1; by[c][1] += n and (not x); by[c][2] += not y
    for c in S.LBL:
        if c in by:
            t, l2, l4 = by[c]
            print(f'    {c:26s} findings {t:4d}  lost: step2 {l2:3d}  AnchorSlice {l4:3d}')
    return {'findings': n, 'step2_kept': a, 'anchorslice_kept': b}


out = {'smartbugs': report('SmartBugs-curated', smartbugs()), 'dappscan': report('DAppSCAN-source', dappscan())}
json.dump(out, open(os.path.join(HERE, 'results', 'revision', 'step2_retention.json'), 'w'), indent=1)
