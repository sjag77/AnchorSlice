#!/usr/bin/env python3
"""Detection on SmartBugs-curated (human-annotated faults) with AnchorSlice.

SmartBugs-curated annotates the fault each contract was collected for, not every fault it
contains, so a negative cell is 'not annotated' rather than 'clean'. The primary measure is
therefore recall of the annotated faults, per category and overall, with contract-level
bootstrap intervals; how many further categories the detector raises per contract is
reported descriptively, not as false positives.

    python3 revision_smartbugs_analysis.py -> results/revision/humanaudited/smartbugs_analysis.json
"""
import json, os
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, 'results', 'revision', 'humanaudited')
CATS = ['Reentrancy', 'Access Control', 'Arithmetic', 'Unchecked Return Values', 'DoS',
        'Bad Randomness', 'Front Running', 'Time manipulation']
recs = [r for r in json.load(open(os.path.join(D, 'smartbugs_anchorslice.json')))['records'] if 'prediction' in r]
g = np.array([[int(r['ground_truth'][c]) for c in CATS] for r in recs])
p = np.array([[int(r['prediction'].get(c, 0)) for c in CATS] for r in recs])
rng = np.random.default_rng(0); B = 10000; idx = rng.integers(0, len(recs), (B, len(recs)))

def rec(gg, pp):
    return (gg & pp).sum() / gg.sum() if gg.sum() else float('nan')

out = {'contracts': len(recs), 'annotated': int(g.sum())}
bs = [rec(g[k], p[k]) for k in idx]
out['recall'] = [float(rec(g, p))] + [float(x) for x in np.nanpercentile(bs, [2.5, 97.5])]
out['per_category'] = {}
for j, c in enumerate(CATS):
    bj = [rec(g[k, j], p[k, j]) for k in idx]
    out['per_category'][c] = {'annotated': int(g[:, j].sum()), 'found': int((g[:, j] & p[:, j]).sum()),
                              'recall': float(rec(g[:, j], p[:, j])),
                              'ci95': [float(x) for x in np.nanpercentile(bj, [2.5, 97.5])],
                              'raised_on_unannotated': int((p[:, j] & (1 - g[:, j])).sum())}
out['contracts_all_annotated_found'] = int(((p >= g).all(1)).sum())
out['contracts_any_annotated_found'] = int(((p & g).any(1)).sum())
out['extra_categories_per_contract'] = float((p & (1 - g)).sum(1).mean())
out['tokens_per_contract'] = float(np.mean([r['usage']['total_tokens'] for r in recs]))
out['cost_usd'] = float(sum(r['cost_usd'] for r in recs))
json.dump(out, open(os.path.join(D, 'smartbugs_analysis.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
