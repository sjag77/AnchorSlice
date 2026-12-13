#!/usr/bin/env python3
"""Statement-level evidence retention on SmartBugs-curated (revision, reviewer issue 1).

For every manually annotated vulnerable line, run the FROZEN slicer used for the
reported experiments (slice2_exp200) and record whether the line survives in the
slice, and whether it sits inside a block tagged with the annotated category.

    python3 revision_smartbugs_retention.py [--slicer slice_r1] [--force]

--force disables the small-contract guard, so every contract is actually sliced
(SmartBugs contracts are small: without it 134 of 143 are sent whole).
"""
import argparse, importlib, json, os, sys
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), 'data', 'external', 'smartbugs-curated')
OUT_DIR = os.path.join(os.path.dirname(__file__), 'results', 'revision')
S = None
FORCE = False

MAP = {'reentrancy': 'Reentrancy', 'access_control': 'Access Control',
       'arithmetic': 'Arithmetic', 'unchecked_low_level_calls': 'Unchecked Return Values',
       'denial_of_service': 'DoS', 'bad_randomness': 'Bad Randomness',
       'front_running': 'Front Running', 'time_manipulation': 'Time manipulation'}


def analyse(src, cap=10, pad=2):
    r = S.slice_source(src, cap, pad)
    L = r['lines']
    rendered = S.render(src, '', cap, pad)
    whole = (not FORCE) and 'too small to slice' in rendered.split('\n', 1)[0]
    kept, tagged = set(r['header']) | set(r.get('context', [])), defaultdict(set)
    for a, b, tags, fs in r['blocks']:
        kept.update(range(a, b + 1)); kept.add(fs)
        for k in range(a, b + 1):
            tagged[k].update(tags)
    bare = sum(len(l) for l in L if l.strip())
    return L, whole, kept, tagged, len(rendered), bare, len(src)


def main():
    global S, FORCE
    ap = argparse.ArgumentParser()
    ap.add_argument('--slicer', default='slice2_exp200')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    S = importlib.import_module(a.slicer); FORCE = a.force
    OUT = os.path.join(OUT_DIR, f'smartbugs_retention_{a.slicer}{"_forced" if FORCE else ""}.json')
    vulns = json.load(open(os.path.join(ROOT, 'vulnerabilities.json')))
    rows, sizes = [], []
    for e in vulns:
        src = open(os.path.join(ROOT, e['path']), errors='ignore').read()
        L, whole, kept, tagged, n_slice, n_bare, n_src = analyse(src)
        sizes.append((n_src, n_slice, whole))
        for v in e['vulnerabilities']:
            cat = MAP.get(v['category'])
            if not cat:
                continue
            for ln in v['lines']:
                k = ln - 1
                code = L[k].strip() if 0 <= k < len(L) else ''
                kept_line = whole or k in kept
                rows.append({'contract': e['path'], 'category': cat, 'line': ln,
                             'code': code[:90], 'whole_file': whole,
                             'retained': bool(kept_line),
                             'correct_tag': (not whole) and cat in tagged.get(k, set()),
                             'tags_on_line': sorted(tagged.get(k, set()))})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump({'rows': rows, 'sizes': sizes}, open(OUT, 'w'), indent=1)

    print(f'{"category":26s}{"lines":>6s}{"retained":>10s}{"correct tag":>13s}{"whole file":>12s}')
    by = defaultdict(list)
    for r in rows:
        by[r['category']].append(r)
    for c in S.LBL:
        g = by.get(c, [])
        if not g:
            continue
        sl = [r for r in g if not r['whole_file']]
        print(f'{c:26s}{len(g):6d}{sum(r["retained"] for r in g)/len(g):10.3f}'
              f'{(sum(r["correct_tag"] for r in sl)/len(sl) if sl else float("nan")):13.3f}'
              f'{sum(r["whole_file"] for r in g):12d}')
    n = len(rows); sl = [r for r in rows if not r['whole_file']]
    print(f'{"ALL":26s}{n:6d}{sum(r["retained"] for r in rows)/n:10.3f}'
          f'{sum(r["correct_tag"] for r in sl)/len(sl):13.3f}{n-len(sl):12d}')
    tot_src = sum(s[0] for s in sizes); tot_slice = sum(s[1] for s in sizes)
    print(f'\ncontracts {len(sizes)}, sent whole {sum(s[2] for s in sizes)}, '
          f'slice/source chars {tot_slice/tot_src:.1%}')
    print('\nlines NOT retained:')
    for r in rows:
        if not r['retained']:
            print(f'  {r["category"]:24s} {r["contract"]}:{r["line"]}  {r["code"]}')
    print('\nretained but WITHOUT the correct tag (sliced contracts only):')
    for r in sl:
        if r['retained'] and not r['correct_tag']:
            print(f'  {r["category"]:24s} {r["contract"]}:{r["line"]}  tags={r["tags_on_line"]}  {r["code"]}')


if __name__ == '__main__':
    main()
