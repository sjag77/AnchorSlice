#!/usr/bin/env python3
"""Statement-level evidence retention on DAppSCAN-source (revision, reviewer issues 1 and 6).

DAppSCAN maps weaknesses reported in professional audit reports to the file and line
of real DApp projects. Each audited line whose SWC class maps to one of our eight
DASP categories is checked against the slice of its file: is the line retained, and
is it inside a block tagged with the mapped category?

    python3 revision_dappscan_retention.py [--slicer slice_r1] [--force]
"""
import argparse, glob, importlib, json, os, re
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, 'data', 'external', 'dappscan')
OUT_DIR = os.path.join(HERE, 'results', 'revision')

# SWC registry -> DASP Top 10 (categories 1-8). Classes with no DASP counterpart
# (compiler version, floating pragma, code with no effects, unused variables,
# shadowing, typographical errors, ...) are excluded.
SWC2DASP = {
    '107': 'Reentrancy',
    '100': 'Access Control', '105': 'Access Control', '106': 'Access Control',
    '112': 'Access Control', '115': 'Access Control', '118': 'Access Control',
    '124': 'Access Control',
    '101': 'Arithmetic',
    '104': 'Unchecked Return Values',
    '113': 'DoS', '126': 'DoS', '128': 'DoS',
    '120': 'Bad Randomness',
    '114': 'Front Running',
    '116': 'Time manipulation',
}


def lines_of(spec):
    """'L132' -> [132]; 'L10-L14' or 'L10-14' -> [10..14]; several separated by ','"""
    out = []
    for part in re.split(r'[,;]\s*', str(spec)):
        m = re.findall(r'\d+', part)
        if len(m) == 1:
            out.append(int(m[0]))
        elif len(m) >= 2:
            a, b = int(m[0]), int(m[1])
            if a <= b and b - a < 200:
                out.extend(range(a, b + 1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--slicer', default='slice_r1')
    ap.add_argument('--force', action='store_true', help='disable the small-file guard')
    a = ap.parse_args()
    S = importlib.import_module(a.slicer)

    rows, sizes, skipped = [], [], defaultdict(int)
    cache = {}
    for jf in sorted(glob.glob(os.path.join(ROOT, 'DAppSCAN-source', 'SWCsource', '**', '*.json'),
                            recursive=True)):
        try:
            j = json.load(open(jf, errors='ignore'))
        except Exception:
            skipped['unreadable label file'] += 1
            continue
        sol = os.path.join(ROOT, j.get('filePath', ''))
        if not os.path.isfile(sol):
            skipped['source file missing'] += 1
            continue
        if sol not in cache:
            src = open(sol, errors='ignore').read()
            r = S.slice_source(src)
            rendered = S.render(src, '')
            whole = (not a.force) and 'too small to slice' in rendered.split('\n', 1)[0]
            kept, tagged = set(r['header']) | set(r.get('context', [])), defaultdict(set)
            for x, y, tags, fs in r['blocks']:
                kept.update(range(x, y + 1)); kept.add(fs)
                for k in range(x, y + 1):
                    tagged[k].update(tags)
            cache[sol] = (r['lines'], whole, kept, tagged)
            sizes.append((len(src), len(rendered), whole,
                          sum(1 for l in r['lines'] if l.strip())))
        L, whole, kept, tagged = cache[sol]
        for w in j.get('SWCs', []):
            m = re.search(r'SWC-(\d+)', w.get('category', ''))
            cat = SWC2DASP.get(m.group(1)) if m else None
            if not cat:
                skipped['SWC class outside DASP 1-8'] += 1
                continue
            lns = [n for n in lines_of(w.get('lineNumber', '')) if 1 <= n <= len(L)]
            code_lns = [n for n in lns if L[n - 1].strip()]
            if not code_lns:
                skipped['no code line in reported range'] += 1
                continue
            # a finding is retained if any of its reported code lines survives
            ret = whole or any(n - 1 in kept for n in code_lns)
            tag = (not whole) and any(cat in tagged.get(n - 1, set()) for n in code_lns)
            rows.append({'file': os.path.relpath(sol, ROOT), 'swc': m.group(1), 'category': cat,
                         'lines': code_lns[:5], 'function': w.get('function', ''),
                         'whole_file': whole, 'retained': bool(ret), 'correct_tag': bool(tag),
                         'code': L[code_lns[0] - 1].strip()[:90]})

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f'dappscan_retention_{a.slicer}{"_forced" if a.force else ""}.json')
    json.dump({'rows': rows, 'sizes': sizes, 'skipped': dict(skipped)}, open(out, 'w'), indent=1)

    by = defaultdict(list)
    for r in rows:
        by[r['category']].append(r)
    print(f'{"category":26s}{"findings":>9s}{"retained":>10s}{"correct tag":>13s}{"whole":>7s}')
    for c in S.LBL:
        g = by.get(c, [])
        if not g:
            continue
        sl = [r for r in g if not r['whole_file']]
        ct = sum(r['correct_tag'] for r in sl) / len(sl) if sl else float('nan')
        print(f'{c:26s}{len(g):9d}{sum(r["retained"] for r in g)/len(g):10.3f}{ct:13.3f}'
              f'{sum(r["whole_file"] for r in g):7d}')
    sl = [r for r in rows if not r['whole_file']]
    print(f'{"ALL":26s}{len(rows):9d}{sum(r["retained"] for r in rows)/len(rows):10.3f}'
          f'{sum(r["correct_tag"] for r in sl)/max(len(sl),1):13.3f}{len(rows)-len(sl):7d}')
    files = len(sizes)
    print(f'\nfiles {files}, sent whole {sum(s[2] for s in sizes)}, '
          f'median non-blank lines {sorted(s[3] for s in sizes)[files//2]}, '
          f'slice/source chars {sum(s[1] for s in sizes)/sum(s[0] for s in sizes):.1%}')
    print('skipped:', dict(skipped))
    miss = [r for r in rows if not r['retained']]
    print(f'\nfindings NOT retained: {len(miss)}')
    for r in miss[:40]:
        print(f'  {r["category"]:24s} SWC-{r["swc"]} {r["file"][-70:]}:{r["lines"][0]}  {r["code"]}')


if __name__ == '__main__':
    main()
