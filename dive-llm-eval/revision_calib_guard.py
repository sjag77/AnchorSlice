#!/usr/bin/env python3
"""Does DIVE label arithmetic when every arithmetic write is bounds-checked first?
Lexical check on DIVE contracts outside the 200, DIVE-2000 and the tuning set. No model calls."""
import json, os, random, re, sys
from prepare_samples import load_labels
import slice_r1 as S
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'results')
lab = load_labels(os.path.join(H, 'data/Labels/DIVE_Labels.csv'))
src = os.path.join(H, 'data/external/dive_src')
excl = {s['contractID'] for s in json.load(open(os.path.join(R, 'exp200/samples_200.json')))['samples']}
excl |= set(open(os.path.join(R, 'revision/sample2000_ids.txt')).read().split())
excl |= set(open(os.path.join(R, 'revision/calibration/round_0/tune_ids.txt')).read().split())

ARITH = re.compile(r'([\w\.\[\]]+)\s*([+\-*])=\s*|=\s*([\w\.\[\]\(\)]+)\s*([+\-*])\s*([\w\.\[\]\(\)]+)')
COND = re.compile(r'\b(require|assert|if)\s*\((.*)')

def analyse(text):
    """Returns (n_arith, n_unguarded) over pre-0.8, non-SafeMath arithmetic writes."""
    lines = S.strip_comments(text).split('\n')
    n = u = 0
    for fs, fe, _sig in S.functions(lines):
        conds = []
        for k in range(fs, fe + 1):
            l = lines[k]
            m = COND.search(l)
            if m and re.search(r'[<>]=?', m.group(2)):
                conds.append(re.sub(r'\s+', '', m.group(2)))
            for a in ARITH.finditer(l):
                if 'for' in l and '(' in l and ('++' in l or '--' in l):
                    continue
                if a.group(1):
                    tgt = re.sub(r'\s+', '', a.group(1))
                else:
                    tgt = re.sub(r'\s+', '', a.group(3))
                if re.fullmatch(r'\d+', tgt or ''):
                    continue
                n += 1
                if not any(tgt in c for c in conds):
                    u += 1
    return n, u

rows = []
pool = sorted(c for c in lab if c not in excl and os.path.exists(os.path.join(src, c + '.sol')))
random.Random(7).shuffle(pool)
for c in pool[:4000]:
    t = open(os.path.join(src, c + '.sol'), errors='ignore').read()
    if not (1200 <= len(t) <= 30000): continue
    m = re.search(r'pragma\s+solidity\s*[\^>=<~\s]*0\.(\d+)', t)
    if not m or int(m.group(1)) >= 8: continue
    if re.search(r'SafeMath|\.add\(|\.sub\(|\.mul\(', t): continue
    n, u = analyse(t)
    if n == 0: continue
    rows.append((c, n, u, lab[c]['Arithmetic']))
def rate(xs): return f'{sum(x[3] for x in xs)}/{len(xs)} = {sum(x[3] for x in xs)/max(len(xs),1):.2f}'
print('pre-0.8, no SafeMath, with arithmetic:', len(rows))
print('  all arithmetic guarded  :', rate([r for r in rows if r[2] == 0]))
print('  1-2 unguarded            :', rate([r for r in rows if 1 <= r[2] <= 2]))
print('  3+ unguarded             :', rate([r for r in rows if r[2] >= 3]))
print('  share guarded >= 80%     :', rate([r for r in rows if r[2] <= 0.2 * r[1]]))
print('  share guarded < 80%      :', rate([r for r in rows if r[2] > 0.2 * r[1]]))
json.dump(rows, open(os.path.join(R, 'revision/calibration/round_1/guard_validation.json'), 'w'))
