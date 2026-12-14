#!/usr/bin/env python3
"""Operational views (alerting, selective prediction) for step 2 and AnchorSlice (step 4).
Writes results/revision/ablation/operational_step4.json; earlier files are not touched."""
import json, os
import numpy as np
import revision_statistics as RS
from revision_operational import conf_tensor
H = os.path.dirname(os.path.abspath(__file__)); A = os.path.join(H, 'results/revision/ablation/')
arms = {'S2': RS.load(A + 'step2_libraries.json'), 'S4': RS.load(A + 'step4_anchorslice.json')}
ids = sorted(set.intersection(*[set(v) for v in arms.values()]), key=int)
gold, pred = RS.tensors(arms, ids); out = {}; vul = gold.any(1)
for k, p in pred.items():
    out.setdefault('alerting', {})[k] = {'any_correct': float(((p & gold).any(1) & vul).sum() / vul.sum()),
        'all_categories': float(((p >= gold).all(1) & vul).sum() / vul.sum()),
        'silent': float((~p.any(1) & vul).sum() / vul.sum()), 'clean_alarmed': int((p.any(1) & ~vul).sum()), 'clean': int((~vul).sum())}
    cert = np.abs(conf_tensor(arms[k], ids) - 0.5); g, q = gold.ravel(), p.ravel()
    order = np.argsort(-cert.ravel(), kind='stable'); rows = []
    for cov in (1.0, 0.9, 0.8, 0.7):
        kp = order[:int(len(order) * cov)]; tp = (q[kp] & g[kp]).sum(); fp = (q[kp] & (1 - g[kp])).sum(); fn = ((1 - q[kp]) & g[kp]).sum()
        rows.append([cov, float(tp / (tp + fp)), float(tp / (tp + fn)), float(2 * tp / (2 * tp + fp + fn))])
    rng = np.random.default_rng(0); f80 = []
    for _ in range(2000):
        idx = rng.integers(0, len(ids), len(ids)); c = cert[idx].ravel(); gg = gold[idx].ravel(); pp = p[idx].ravel()
        kp = np.argsort(-c, kind='stable')[:int(c.size * .8)]
        tp = (pp[kp] & gg[kp]).sum(); fp = (pp[kp] & (1 - gg[kp])).sum(); fn = ((1 - pp[kp]) & gg[kp]).sum()
        f80.append(2 * tp / (2 * tp + fp + fn))
    conf = conf_tensor(arms[k], ids).ravel(); corr = (q == g)
    out.setdefault('selective', {})[k] = {'rows': rows, 'f1_80_ci': [float(x) for x in np.percentile(f80, [2.5, 97.5])],
        'acc_conf0': float(corr[conf <= .05].mean()), 'acc_conf1': float(corr[conf >= .95].mean()), 'acc_conf05': float(corr[np.abs(conf - .5) < .05].mean())}
json.dump(out, open(A + 'operational_step4.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
