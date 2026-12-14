#!/usr/bin/env python3
"""Run-to-run variation of the cleanup arm and AnchorSlice (Reviewers 1 and 2: repeated runs).

Run 1 of each arm is the ablation run (results/revision/ablation/step2_libraries.json and
step4_anchorslice.json); runs 2 and 3 come from the 'repeats' queue (results/revision/repeats/).
Whatever runs exist are used.

Reports
  * micro / macro F1 and agreement of every run, and their spread per arm
  * cell instability: share of the 1,600 cells whose label changes between runs of one arm
  * the AnchorSlice - cleanup difference in every pairing of runs
  * the difference with run variation included: TP/FP/FN pooled over the runs of each arm,
    contract-level paired bootstrap (contracts resampled, all runs of a contract kept together),
    and a sign-flip permutation test on the per-contract mean number of correct cells
Writes results/revision/repeats/repeats_analysis.json.
"""
import json, os, itertools
import numpy as np
import revision_statistics as RS

H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'results', 'revision')
RUNS = {'cleanup': [os.path.join(R, 'ablation', 'step2_libraries.json')] +
                   [os.path.join(R, 'repeats', f'cleanup_run{k}.json') for k in (2, 3)],
        'anchorslice': [os.path.join(R, 'ablation', 'step4_anchorslice.json')] +
                       [os.path.join(R, 'repeats', f'anchorslice_run{k}.json') for k in (2, 3)]}
HELD = set(open(os.path.join(H, 'results', 'exp200', 'selected_ids_130.txt')).read().split())


def complete(p):
    if not os.path.exists(p):
        return False
    s = json.load(open(p)).get('summary', {})
    return s.get('contracts_evaluated', 0) >= 200


def f1(g, p):
    tp = (p & g).sum(); fp = (p & (1 - g)).sum(); fn = ((1 - p) & g).sum()
    return 2 * tp / (2 * tp + fp + fn)


def main(B=10000):
    runs = {a: [RS.load(p) for p in ps if complete(p)] for a, ps in RUNS.items()}
    ids = sorted(set.intersection(*[set(r) for rs in runs.values() for r in rs]), key=int)
    gold = np.array([[int(runs['cleanup'][0][i]['ground_truth'][c]) for c in RS.CATS] for i in ids])
    pred = {a: [np.array([[int(r[i]['prediction'].get(c, 0)) for c in RS.CATS] for i in ids]) for r in rs]
            for a, rs in runs.items()}
    out = {'n_contracts': len(ids), 'runs': {a: len(v) for a, v in pred.items()}}
    for sub, mask in (('all', np.ones(len(ids), bool)), ('heldout', np.array([i in HELD for i in ids]))):
        g = gold[mask]; o = out[sub] = {}
        for a, ps in pred.items():
            m = [RS.metrics(g, p[mask]) for p in ps]
            o[a] = {'micro_f1': [float(x['micro_f1']) for x in m], 'macro_f1': [float(x['macro_f1']) for x in m],
                    'agreement': [float(x['agreement']) for x in m]}
            o[a]['micro_sd'] = float(np.std(o[a]['micro_f1'], ddof=1)) if len(m) > 1 else None
            o[a]['micro_range'] = float(max(o[a]['micro_f1']) - min(o[a]['micro_f1']))
            if len(ps) > 1:
                o[a]['cell_instability'] = float(np.mean([(x[mask] != y[mask]).mean()
                                                          for x, y in itertools.combinations(ps, 2)]))
        o['pairwise_diff'] = [float(f1(g, y[mask]) - f1(g, x[mask]))
                              for x in pred['cleanup'] for y in pred['anchorslice']]
        # pooled over runs, contracts resampled with all their runs
        S = np.stack([p[mask] for p in pred['anchorslice']], 0)   # runs x n x 8
        C = np.stack([p[mask] for p in pred['cleanup']], 0)
        def pooled(gg, P):
            tp = (P & gg).sum(); fp = (P & (1 - gg)).sum(); fn = ((1 - P) & gg).sum()
            return 2 * tp / (2 * tp + fp + fn)
        d0 = pooled(g, S) - pooled(g, C)
        rng = np.random.default_rng(0); n = g.shape[0]; bs = []
        for _ in range(B):
            k = rng.integers(0, n, n)
            bs.append(pooled(g[k], S[:, k]) - pooled(g[k], C[:, k]))
        lo, hi = np.percentile(bs, [2.5, 97.5])
        dc = (S == g).sum(2).mean(0) - (C == g).sum(2).mean(0)     # per-contract mean correct cells
        null = (rng.choice([-1.0, 1.0], size=(20000, n)) * dc).mean(1)
        o['pooled'] = {'anchorslice': float(pooled(g, S)), 'cleanup': float(pooled(g, C)), 'diff': float(d0),
                       'ci95': [float(lo), float(hi)], 'perm_p': float((np.abs(null) >= abs(dc.mean()) - 1e-12).mean())}
    os.makedirs(os.path.join(R, 'repeats'), exist_ok=True)
    json.dump(out, open(os.path.join(R, 'repeats', 'repeats_analysis.json'), 'w'), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
