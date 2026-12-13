#!/usr/bin/env python3
"""Operational reading of the detection results (revision, reviewer issue 8).

  1. contract-level alerting: of the contracts with at least one labelled
     vulnerability, how many receive at least one correct alert, and how many
     receive only false alerts or none
  2. selective prediction: the detector reports a confidence per category; cells
     closest to 0.5 are deferred to a human and metrics are computed on the rest
  3. label provenance of the two failing categories, from DIVE's per-tool results

    python3 revision_operational.py
"""
import csv, json, os
import numpy as np
import revision_statistics as RS

HERE = os.path.dirname(os.path.abspath(__file__))
CATS = RS.CATS


def conf_tensor(arm, ids):
    return np.array([[float(arm[i]['confidence'].get(c, 0.5) or 0.5) for c in CATS] for i in ids])


def main():
    arms = {k: RS.load(v) for k, v in RS.DEFAULT_ARMS.items()}
    ids = sorted(set.intersection(*[set(v) for v in arms.values()]), key=int)
    gold, pred = RS.tensors(arms, ids)
    out = {}

    print('== 1. contract-level alerting')
    vul = gold.any(1)
    print(f'contracts with >=1 labelled vulnerability: {vul.sum()} of {len(ids)}')
    for k, p in pred.items():
        hit = ((p & gold).any(1) & vul).sum()
        allcat = ((p >= gold).all(1) & vul).sum()
        none = (~p.any(1) & vul).sum()
        clean_alarm = (p.any(1) & ~vul).sum()
        print(f'  Arm {k}: >=1 correct alert {hit/vul.sum():.3f}   every labelled category flagged '
              f'{allcat/vul.sum():.3f}   no alert at all {none/vul.sum():.3f}   '
              f'alerts on label-clean contracts {clean_alarm}/{(~vul).sum()}')
        out.setdefault('alerting', {})[k] = {'any_correct': hit / vul.sum(),
                                             'all_categories': allcat / vul.sum(),
                                             'silent': none / vul.sum()}

    print('\n== 2. selective prediction (defer the least certain cells to a human)')
    rng = np.random.default_rng(0)
    for k in ('B', 'C'):
        cert = np.abs(conf_tensor(arms[k], ids) - 0.5)
        g, p = gold.ravel(), pred[k].ravel()
        order = np.argsort(-cert.ravel(), kind='stable')
        rows = []
        for cov in (1.0, 0.9, 0.8, 0.7, 0.6):
            keep = order[:int(len(order) * cov)]
            tp = (p[keep] & g[keep]).sum(); fp = (p[keep] & (1 - g[keep])).sum()
            fn = ((1 - p[keep]) & g[keep]).sum()
            pr = tp / (tp + fp); rc = tp / (tp + fn); f1 = 2 * pr * rc / (pr + rc)
            acc = (p[keep] == g[keep]).mean()
            rows.append((cov, acc, pr, rc, f1))
        # contract-level bootstrap CI of F1 at 80% coverage
        n = len(ids); f80 = []
        for _ in range(2000):
            idx = rng.integers(0, n, n)
            c = cert[idx].ravel(); gg = gold[idx].ravel(); pp = pred[k][idx].ravel()
            keep = np.argsort(-c, kind='stable')[:int(c.size * 0.8)]
            tp = (pp[keep] & gg[keep]).sum(); fp = (pp[keep] & (1 - gg[keep])).sum()
            fn = ((1 - pp[keep]) & gg[keep]).sum()
            f80.append(2 * tp / (2 * tp + fp + fn))
        lo, hi = np.percentile(f80, [2.5, 97.5])
        print(f'  Arm {k}: coverage  accuracy  precision  recall  micro-F1')
        for cov, acc, pr, rc, f1 in rows:
            print(f'            {cov:5.0%}     {acc:.3f}     {pr:.3f}   {rc:.3f}    {f1:.3f}')
        print(f'          micro-F1 at 80% coverage, 95% CI [{lo:.3f}, {hi:.3f}]')
        low = np.argsort(cert, axis=None, kind='stable')[:int(cert.size * 0.2)]
        deferred = np.bincount(low % len(CATS), minlength=len(CATS))
        print('          deferred cells by category: ' +
              ', '.join(f'{c} {d}' for c, d in zip(CATS, deferred)))
        out.setdefault('selective', {})[k] = {'rows': rows, 'f1_80_ci': [lo, hi],
                                              'deferred_by_category': dict(zip(CATS, deferred.tolist()))}
        # calibration: accuracy by stated-confidence bin
        conf = conf_tensor(arms[k], ids).ravel(); corr = (p == g)
        bins = np.clip((conf * 10).round().astype(int), 0, 10)
        cal = {b / 10: (float(corr[bins == b].mean()), int((bins == b).sum()))
               for b in range(11) if (bins == b).sum() >= 20}
        print('          accuracy by stated confidence: ' +
              ', '.join(f'{b:.1f}:{a:.2f}' for b, (a, n_) in cal.items()))
        out['selective'][k]['calibration'] = cal

    print('\n== 3. label provenance of the failing categories (DIVE per-tool results)')
    lab = os.path.join(HERE, 'data', 'Labels')
    # Tool_Results.csv splits 3,741 contracts over two rows, each holding some tools'
    # verdicts; the halves never conflict, so they are merged column by column.
    import pandas as pd
    t = pd.read_csv(os.path.join(lab, 'Tool_Results.csv')).groupby('contractID').first()
    tools = {str(i): {k: ('' if pd.isna(v) else str(int(v))) for k, v in row.items()}
             for i, row in t.iterrows()}
    TOOLS = ['MAIAN', 'Mythril', 'Semgrep', 'Slither', 'Solhint', 'VeriSmart']
    for j, c in enumerate(CATS, 1):
        voters = [t for t in TOOLS if any(tools[i].get(f'{t}_{j}', '') != '' for i in ids)]
        novote = sum(all(tools[i].get(f'{t}_{j}', '') == '' for t in voters) for i in ids)
        print(f'  {c:24s} tools voting in sample: {", ".join(voters):40s} '
              f'contracts with no tool verdict: {novote}')
        out.setdefault('provenance', {})[c] = {'voters': voters, 'no_verdict': novote}
    fr = CATS.index('Front Running')
    unexamined = {i for i in ids if tools[i].get('Mythril_7', '') == ''}
    fpA = [i for n, i in enumerate(ids) if pred['A'][n, fr] and not gold[n, fr]]
    print(f'  Front Running: {len(unexamined)} of {len(ids)} contracts have no Mythril verdict; '
          f'{sum(i in unexamined for i in fpA)} of Arm A\'s {len(fpA)} front-running '
          f'false positives fall on them')
    out['front_running'] = {'unexamined': len(unexamined), 'armA_fp': len(fpA),
                            'armA_fp_unexamined': sum(i in unexamined for i in fpA)}
    json.dump(out, open(os.path.join(HERE, 'results', 'revision', 'operational.json'), 'w'),
              indent=1, default=float)


if __name__ == '__main__':
    main()
