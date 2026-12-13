#!/usr/bin/env python3
"""Statistics for the resubmission (reviewer issues 2, 8 and 13).

Replaces the cell-level McNemar test, which treats the eight labels of one contract
as independent, with contract-level analyses:
  * paired cluster bootstrap over contracts (all arms resampled together)
    -> 95% CIs for every metric and every between-arm difference
  * equivalence of Arms B and C (two one-sided tests = 90% CI inside the margin)
  * sign-flip permutation test on per-contract differences in correct cells
  * GEE logistic model of cell correctness, exchangeable within contract
  * macro-F1 and per-category precision / recall / F1 with CIs
  * the 130 held-out contracts reported in full
  * prevalence-adjusted metrics at DIVE-wide category rates

    python3 revision_statistics.py [--arms A=... B=... C=...] [--boot 10000]
"""
import argparse, csv, json, os, random
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FINAL = os.path.join(HERE, 'results', 'exp200', 'final200')
DEFAULT_ARMS = {'A': os.path.join(FINAL, 'arm1_simple_full.json'),
                'B': os.path.join(FINAL, 'armB_full_cal5.json'),
                'C': os.path.join(FINAL, 'arm2_v5_slice2.json')}
CATS = ['Reentrancy', 'Access Control', 'Arithmetic', 'Unchecked Return Values',
        'DoS', 'Bad Randomness', 'Front Running', 'Time manipulation']


def load(path):
    recs = json.load(open(path))['records']
    return {r['contractID']: r for r in recs}


def tensors(arms, ids):
    """gold[n, 8] and pred[arm][n, 8] as 0/1 arrays in a fixed contract order"""
    first = next(iter(arms.values()))
    gold = np.array([[int(first[i]['ground_truth'][c]) for c in CATS] for i in ids])
    pred = {a: np.array([[int(arms[a][i]['prediction'].get(c, 0)) for c in CATS] for i in ids])
            for a in arms}
    return gold, pred


def metrics(g, p):
    tp = (p & g).sum(0); fp = (p & (1 - g)).sum(0); fn = ((1 - p) & g).sum(0)
    TP, FP, FN = tp.sum(), fp.sum(), fn.sum()
    prec = TP / (TP + FP) if TP + FP else 0.0
    rec = TP / (TP + FN) if TP + FN else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    with np.errstate(invalid='ignore', divide='ignore'):
        cp = np.where(tp + fp > 0, tp / (tp + fp), 0.0)
        cr = np.where(tp + fn > 0, tp / (tp + fn), 0.0)
        cf = np.where(cp + cr > 0, 2 * cp * cr / (cp + cr), 0.0)
    agree = (p == g).mean()
    po = agree; pe = p.mean() * g.mean() + (1 - p.mean()) * (1 - g.mean())
    kappa = (po - pe) / (1 - pe) if pe < 1 else 0.0
    exact = (p == g).all(1).mean()
    return {'precision': prec, 'recall': rec, 'micro_f1': f1, 'macro_f1': cf.mean(),
            'agreement': agree, 'kappa': kappa, 'exact_match': exact,
            'cat_precision': cp, 'cat_recall': cr, 'cat_f1': cf}


SCALARS = ['precision', 'recall', 'micro_f1', 'macro_f1', 'agreement', 'kappa', 'exact_match']


def bootstrap(gold, pred, B, seed=0):
    rng = np.random.default_rng(seed)
    n = gold.shape[0]
    out = {a: {k: [] for k in SCALARS + ['cat_f1', 'cat_precision', 'cat_recall']} for a in pred}
    for _ in range(B):
        idx = rng.integers(0, n, n)
        g = gold[idx]
        for a in pred:
            m = metrics(g, pred[a][idx])
            for k in out[a]:
                out[a][k].append(m[k])
    return {a: {k: np.array(v) for k, v in d.items()} for a, d in out.items()}


def ci(x, level=0.95):
    lo, hi = np.percentile(x, [(1 - level) / 2 * 100, (1 + level) / 2 * 100], axis=0)
    return lo, hi


def signflip(gold, pa, pb, R=20000, seed=1):
    """paired sign-flip permutation on per-contract differences in correct cells"""
    d = ((pa == gold).sum(1) - (pb == gold).sum(1)).astype(float)
    obs = d.mean()
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(R, d.size))
    null = (signs * d).mean(1)
    return obs, (np.abs(null) >= abs(obs) - 1e-12).mean()


def gee(gold, pa, pb):
    import pandas as pd
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    rows = []
    for arm, p in (('ref', pa), ('alt', pb)):
        for i in range(gold.shape[0]):
            for j in range(gold.shape[1]):
                rows.append({'contract': i, 'cat': CATS[j], 'arm': arm,
                             'correct': int(p[i, j] == gold[i, j])})
    df = pd.DataFrame(rows)
    m = smf.gee('correct ~ C(arm, Treatment("ref")) + C(cat)', 'contract', df,
                family=sm.families.Binomial(), cov_struct=sm.cov_struct.Exchangeable()).fit()
    name = [k for k in m.params.index if k.startswith('C(arm')][0]
    return float(np.exp(m.params[name])), float(m.pvalues[name])


def mcnemar_cells(gold, pa, pb):
    from scipy.stats import binomtest
    a = ((pa == gold) & (pb != gold)).sum(); b = ((pa != gold) & (pb == gold)).sum()
    return int(a), int(b), binomtest(min(a, b), a + b, 0.5).pvalue if a + b else 1.0


def prevalence_adjusted(gold, pred, prev, N=200):
    """expected confusion counts if each category had its DIVE-wide prevalence"""
    out = {}
    for a, p in pred.items():
        TP = FP = FN = 0.0; f1s = []
        for j, c in enumerate(CATS):
            g, q = gold[:, j], p[:, j]
            pos, neg = g.sum(), (1 - g).sum()
            sens = (q & g).sum() / pos if pos else 0.0
            fpr = (q & (1 - g)).sum() / neg if neg else 0.0
            P = prev[c] * N; Nn = N - P
            tp, fp, fn = sens * P, fpr * Nn, (1 - sens) * P
            TP += tp; FP += fp; FN += fn
            pr = tp / (tp + fp) if tp + fp else 0.0
            f1s.append(2 * pr * sens / (pr + sens) if pr + sens else 0.0)
        pr = TP / (TP + FP); rc = TP / (TP + FN)
        out[a] = {'precision': pr, 'recall': rc, 'micro_f1': 2 * pr * rc / (pr + rc),
                  'macro_f1': float(np.mean(f1s)), 'cat_f1': f1s}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arms', nargs='*', help='NAME=path.json ...')
    ap.add_argument('--boot', type=int, default=10000)
    ap.add_argument('--margin', type=float, default=0.05)
    ap.add_argument('--out', default=os.path.join(HERE, 'results', 'revision', 'statistics.json'))
    a = ap.parse_args()
    paths = dict(x.split('=', 1) for x in a.arms) if a.arms else DEFAULT_ARMS
    arms = {k: load(v) for k, v in paths.items()}
    ids = sorted(set.intersection(*[set(v) for v in arms.values()]), key=int)
    held = {f[:-4] for f in os.listdir(os.path.join(HERE, 'data', 'src130'))}
    with open(os.path.join(HERE, 'data', 'Labels', 'DIVE_Labels.csv')) as f:
        rows = list(csv.DictReader(f))
    prev = {c: sum(r[c] == '1' for r in rows) / len(rows) for c in CATS}

    report = {'n_contracts': len(ids), 'arms': list(arms), 'margin': a.margin}
    for subset, sid in (('all', ids), ('heldout', [i for i in ids if i in held])):
        gold, pred = tensors(arms, sid)
        point = {k: metrics(gold, p) for k, p in pred.items()}
        boot = bootstrap(gold, pred, a.boot)
        print(f'\n===== {subset}: {len(sid)} contracts, {a.boot} contract-level bootstrap resamples')
        print(f'{"metric":13s}' + ''.join(f'{k:>24s}' for k in arms))
        sec = {}
        for m in SCALARS:
            line = f'{m:13s}'
            for k in arms:
                lo, hi = ci(boot[k][m])
                line += f'   {point[k][m]:.3f} [{lo:.3f}, {hi:.3f}]'
                sec.setdefault(k, {})[m] = [float(point[k][m]), float(lo), float(hi)]
            print(line)
        diffs = {}
        names = list(arms)
        pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i + 1, len(names))]
        print(f'\n{"difference":11s}{"micro-F1 [95% CI]":>26s}{"90% CI":>20s}{"macro-F1 [95% CI]":>26s}'
              f'{"perm p":>9s}{"GEE OR, p":>18s}{"cell McNemar p":>16s}')
        for x, y in pairs:
            dm = boot[y]['micro_f1'] - boot[x]['micro_f1']
            dM = boot[y]['macro_f1'] - boot[x]['macro_f1']
            lo, hi = ci(dm); lo9, hi9 = ci(dm, 0.90); Lo, Hi = ci(dM)
            _obs, pp = signflip(gold, pred[y], pred[x])
            orr, gp = gee(gold, pred[x], pred[y])
            ca, cb, mp = mcnemar_cells(gold, pred[x], pred[y])
            d0 = point[y]['micro_f1'] - point[x]['micro_f1']
            D0 = point[y]['macro_f1'] - point[x]['macro_f1']
            print(f'{y} - {x:7s}{d0:+8.3f} [{lo:+.3f}, {hi:+.3f}]  [{lo9:+.3f}, {hi9:+.3f}]'
                  f'{D0:+9.3f} [{Lo:+.3f}, {Hi:+.3f}]{pp:9.4f}   {orr:5.2f}, {gp:.2e}{mp:14.2e}')
            diffs[f'{y}-{x}'] = {'micro_f1': [float(d0), float(lo), float(hi)],
                                 'micro_f1_90': [float(lo9), float(hi9)],
                                 'macro_f1': [float(D0), float(Lo), float(Hi)],
                                 'perm_p': float(pp), 'gee_or': orr, 'gee_p': gp,
                                 'cell_mcnemar': [ca, cb, float(mp)],
                                 'equivalent_at_margin': bool(-a.margin < lo9 and hi9 < a.margin),
                                 'smallest_equivalence_margin': float(max(abs(lo9), abs(hi9)))}
        print(f'\nequivalence (TOST, alpha 0.05 = 90% CI inside +/-margin):')
        for k, v in diffs.items():
            print(f'  {k}: smallest margin at which equivalence holds = '
                  f'{v["smallest_equivalence_margin"]:.3f}   equivalent at {a.margin}: {v["equivalent_at_margin"]}')
        cat = {}
        print(f'\nper-category F1 [95% CI]')
        for j, c in enumerate(CATS):
            line = f'  {c:24s}'
            for k in arms:
                lo, hi = ci(boot[k]['cat_f1'][:, j])
                line += f'   {point[k]["cat_f1"][j]:.2f} [{lo:.2f}, {hi:.2f}]'
                cat.setdefault(k, {})[c] = {
                    'precision': float(point[k]['cat_precision'][j]),
                    'recall': float(point[k]['cat_recall'][j]),
                    'f1': [float(point[k]['cat_f1'][j]), float(lo), float(hi)]}
            print(line)
        report[subset] = {'metrics': sec, 'differences': diffs, 'per_category': cat}
        if subset == 'all':
            adj = prevalence_adjusted(gold, pred, prev)
            print('\nprevalence-adjusted to DIVE-wide category rates:')
            for k, v in adj.items():
                print(f'  {k}: precision {v["precision"]:.3f}  recall {v["recall"]:.3f}  '
                      f'micro-F1 {v["micro_f1"]:.3f}  macro-F1 {v["macro_f1"]:.3f}')
            report['prevalence'] = prev
            report['prevalence_adjusted'] = adj
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(report, open(a.out, 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()
