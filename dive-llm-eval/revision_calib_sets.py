#!/usr/bin/env python3
"""Build the calibration tuning set (outside the 200 and DIVE-2000) and check set
(worst development contracts) for the weak categories. Deterministic, no model calls."""
import json, os, random, sys
from prepare_samples import load_labels, find_source_dir, read_source, DASP
from revision_dashboard import B as FULL
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'results')
OUT = os.path.join(R, 'revision', 'calibration', 'round_0')
WEAK = ['Arithmetic', 'Unchecked Return Values', 'DoS', 'Front Running']
lab = load_labels(os.path.join(H, 'data/Labels/DIVE_Labels.csv'))
size = dict(l.split('\t') for l in open(os.path.join(H, 'data/sol_index.tsv')).read().split('\n') if '\t' in l)
s200 = json.load(open(os.path.join(R, 'exp200/samples_200.json')))
ids200 = [s['contractID'] for s in s200['samples']]
held = set(open(os.path.join(R, 'exp200/selected_ids_130.txt')).read().split())
excl = set(ids200) | set(open(os.path.join(R, 'revision/sample2000_ids.txt')).read().split())
src_dir = os.path.join(H, 'data', 'external', 'dive_src')

# tuning: 8 outside contracts, 2 positive per weak category (DoS/FR one each extra), mixed sizes
rng = random.Random(20261214)
pool = [c for c in lab if c not in excl and c in size and 1200 <= int(size[c]) <= 30000]
rng.shuffle(pool)
need = {'Arithmetic': 3, 'Unchecked Return Values': 3, 'DoS': 1, 'Front Running': 1}
tune = []
for cat, k in need.items():
    for c in pool:
        if k == 0: break
        if c not in tune and lab[c][cat]:
            tune.append(c); k -= 1

# check: 8 worst development contracts, counted only in the weak categories, over the complete
# source, the old AnchorSlice run and step 2 (development contracts only, never the held-out 130)
AS = {r['contractID']: r for r in json.load(open(os.path.join(R, 'exp200/final200/arm2_v5_slice2.json')))['records']}
S2 = {r['contractID']: r for r in json.load(open(os.path.join(R, 'revision/ablation/step2_libraries.json')))['records']}
def wrong(c):
    return sum(int(d[c]['ground_truth'][k]) != int(d[c]['prediction'].get(k, 0)) for d in (FULL, AS, S2) for k in WEAK)
dev = [c for c in ids200 if c not in held]
check = sorted(dev, key=lambda c: -wrong(c))[:8]

def write(name, ids):
    open(os.path.join(OUT, name + '_ids.txt'), 'w').write('\n'.join(ids) + '\n')
    smp = []
    for c in ids:
        src = read_source(src_dir, c)
        smp.append({'contractID': c, 'source': src, 'source_chars': len(src), 'truncated': False,
                    'ground_truth': lab[c]})
    json.dump({'dasp': DASP, 'samples': smp}, open(os.path.join(OUT, name + '_samples.json'), 'w'))
    for c in ids:
        print(name, c, size.get(c), ''.join('1' if lab[c][k] else '.' for k in DASP), 'wrong', wrong(c) if c in S2 else '-')
write('tune', tune); write('check', check)
assert not set(check) & held and not set(tune) & excl
