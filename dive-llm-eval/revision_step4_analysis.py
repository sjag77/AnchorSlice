#!/usr/bin/env python3
"""Step 4 (AnchorSlice r2) against step 2 (comments + libraries) on the 200 contracts."""
import json, random, os
from revision_dashboard import scores, CATS
A = 'results/revision/ablation/'
S4 = {r['contractID']: r for r in json.load(open(A + 'step4_anchorslice.json'))['records'] if 'prediction' in r}
S2 = {r['contractID']: r for r in json.load(open(A + 'step2_libraries.json'))['records'] if 'prediction' in r}
FULL = {r['contractID']: r for r in json.load(open('results/exp200/final200/armB_full_cal5.json'))['records']}
OLD = {r['contractID']: r for r in json.load(open('results/exp200/final200/arm2_v5_slice2.json'))['records']}
held = set(open('results/exp200/selected_ids_130.txt').read().split())
ids = sorted(set(S4) & set(S2)); hid = [i for i in ids if i in held]
out = {'n': len(ids), 'n_held': len(hid)}

def boot(a, b, sub, key, B=10000, seed=1):
    rng = random.Random(seed); d = []
    for _ in range(B):
        s = [rng.choice(sub) for _ in sub]
        d.append(scores([a[i] for i in s])[key] - scores([b[i] for i in s])[key])
    d.sort(); obs = scores([a[i] for i in sub])[key] - scores([b[i] for i in sub])[key]
    return {'diff': obs, 'ci95': [d[int(.025 * B)], d[int(.975 * B) - 1]], 'p_le0': sum(x <= 0 for x in d) / B}

def perm(a, b, sub, key, B=10000, seed=2):
    rng = random.Random(seed); obs = scores([a[i] for i in sub])[key] - scores([b[i] for i in sub])[key]; c = 0
    for _ in range(B):
        x, y = [], []
        for i in sub:
            if rng.random() < .5: x.append(a[i]); y.append(b[i])
            else: x.append(b[i]); y.append(a[i])
        c += abs(scores(x)[key] - scores(y)[key]) >= abs(obs)
    return c / B

def percat(d, sub):
    o = {}
    for c in CATS:
        tp = fp = fn = 0
        for i in sub:
            g, p = int(d[i]['ground_truth'][c]), int(d[i]['prediction'].get(c, 0))
            tp += g and p; fp += p and not g; fn += g and not p
        o[c] = {'f1': 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None, 'tp': tp, 'fp': fp, 'fn': fn}
    return o

for name, sub in [('all', ids), ('held130', hid)]:
    o = out[name] = {}
    for lab, d in [('step4', S4), ('step2', S2), ('full_source', FULL), ('old_anchorslice', OLD)]:
        o[lab] = scores([d[i] for i in sub])
    o['boot_micro'] = boot(S4, S2, sub, 'micro'); o['boot_macro'] = boot(S4, S2, sub, 'macro')
    o['perm_micro_p'] = perm(S4, S2, sub, 'micro')
    o['boot_micro_vs_full'] = boot(S4, FULL, sub, 'micro')
out['percat'] = {'step4': percat(S4, ids), 'step2': percat(S2, ids)}
for lab, d in [('step4', S4), ('step2', S2), ('full_source', FULL)]:
    out.setdefault('cost', {})[lab] = {k: sum(f(d[i]) for i in ids) / len(ids) for k, f in
        [('tokens', lambda r: r['usage']['total_tokens']), ('usd', lambda r: r['cost_usd']), ('seconds', lambda r: r['wall_seconds'])]}
json.dump(out, open(A + 'step4_vs_step2.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'percat'}, indent=1, default=lambda x: round(x, 4)))
for c in CATS:
    a, b = out['percat']['step4'][c], out['percat']['step2'][c]
    print(f"{c:25s} step4 {a['f1']:.3f} (fp{a['fp']} fn{a['fn']})  step2 {b['f1']:.3f} (fp{b['fp']} fn{b['fn']})")
