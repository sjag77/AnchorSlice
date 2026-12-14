#!/usr/bin/env python3
"""Corpus cue table for AnchorSlice tags (round 1).

For each category, a shallow decision tree over lexical anchor features is fitted on DIVE
contracts DISJOINT from the 200-contract evaluation sample, DIVE-2000 and the tuning set.
Each leaf gives the reference label rate for contracts showing that anchor pattern; the slicer
prints it on the contract's tag line. Cross-validated AUC is reported against the plain base rate.
No model calls.
"""
import json, os, random, re, pickle
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.model_selection import cross_val_predict
from sklearn.metrics import roc_auc_score, brier_score_loss
from prepare_samples import load_labels, DASP
import slice_r1 as S

H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'results')
OUT = os.path.join(R, 'revision', 'calibration', 'round_1')

def features(t):
    s = S.strip_comments(t)
    m = re.search(r'pragma\s+solidity\s*[\^>=<~\s]*0\.(\d+)', s)
    v = int(m.group(1)) if m else 4
    lines = [l for l in s.split('\n') if l.strip()]
    f = {'minor_version': v, 'code_lines': len(lines),
         'safemath': int(bool(re.search(r'SafeMath|\.add\(|\.sub\(|\.mul\(', s))),
         'unchecked_block': len(re.findall(r'\bunchecked\s*\{', s)),
         'raw_add_sub': len(re.findall(r'[\w\]\)]\s*[+\-]=|[\w\]\)]\s[+\-]\s[\w\(\[]', s)),
         'mul': len(re.findall(r'[\w\]\)]\s*\*\s*[\w\(\[]', s)),
         'div': len(re.findall(r'[\w\]\)]\s*/\s*[\w\(\[]', s)),
         'time_arith': len(re.findall(r'(now|block\.timestamp|block\.number)\s*[+\-*/]|[+\-*/]\s*(now|block\.timestamp)', s)),
         'low_call': len(re.findall(r'\.call\s*[\(\{.]|\.call\.value', s)),
         'send': len(re.findall(r'\.send\s*\(', s)),
         'transfer_eth': len(re.findall(r'\.transfer\s*\(\s*[\w\.]+\s*\)', s)),
         'erc20_transfer': len(re.findall(r'\.transfer(From)?\s*\([^,()]+,', s)),
         'checked_call': len(re.findall(r'(require|if|assert)\s*\([^;]*\.(call|send)\b|\(\s*bool\s+\w+\s*,?[^)]*\)\s*=\s*[^;]*\.call', s)),
         'delegatecall': len(re.findall(r'delegatecall', s)),
         'loops': len(re.findall(r'\b(for|while)\s*\(', s)),
         'loop_over_length': len(re.findall(r'for\s*\([^)]*\.length', s)),
         'push': len(re.findall(r'\.push\s*\(', s)),
         'approve': len(re.findall(r'\bfunction\s+approve\s*\(', s)),
         'swap': len(re.findall(r'\bswap\w*\s*\(', s)),
         'price_set': len(re.findall(r'\bprice\w*\s*=', s, re.I)),
         'payable_fn': len(re.findall(r'\bpayable\b', s)),
         'erc20_like': int(bool(re.search(r'function\s+transferFrom\s*\(', s))),
         'interface_calls': len(re.findall(r'\bI[A-Z]\w*\s*\([^)]*\)\s*\.', s)),
         'modifiers': len(re.findall(r'\bmodifier\b', s)),
         'owner': int(bool(re.search(r'\bowner\b', s))),
         'timestamp': len(re.findall(r'\bnow\b|block\.timestamp', s)),
         }
    return f

def main():
    lab = load_labels(os.path.join(H, 'data/Labels/DIVE_Labels.csv'))
    src = os.path.join(H, 'data/external/dive_src')
    excl = {s['contractID'] for s in json.load(open(os.path.join(R, 'exp200/samples_200.json')))['samples']}
    excl |= set(open(os.path.join(R, 'revision/sample2000_ids.txt')).read().split())
    excl |= set(open(os.path.join(R, 'revision/calibration/round_0/tune_ids.txt')).read().split())
    pool = sorted(c for c in lab if c not in excl and os.path.exists(os.path.join(src, c + '.sol')))
    random.Random(11).shuffle(pool)
    X, Y, ids = [], [], []
    for c in pool[:8000]:
        t = open(os.path.join(src, c + '.sol'), errors='ignore').read()
        if not (1200 <= len(t) <= 30000):
            continue
        X.append(features(t)); Y.append([lab[c][k] for k in DASP]); ids.append(c)
    names = list(X[0]); Xa = np.array([[x[n] for n in names] for x in X]); Ya = np.array(Y)
    print('development pool:', len(ids))
    trees, report = {}, {}
    for j, cat in enumerate(DASP):
        y = Ya[:, j]
        t = DecisionTreeClassifier(max_depth=3, min_samples_leaf=150, random_state=0)
        p = cross_val_predict(t, Xa, y, cv=5, method='predict_proba')[:, 1]
        auc = roc_auc_score(y, p); base = y.mean()
        t.fit(Xa, y); trees[cat] = t
        report[cat] = {'base_rate': float(base), 'cv_auc': float(auc),
                       'brier_tree': float(brier_score_loss(y, p)),
                       'brier_base': float(brier_score_loss(y, np.full_like(p, base))),
                       'rules': export_text(t, feature_names=names, show_weights=True)}
        print(f'{cat:26s} base {base:.2f}  cv AUC {auc:.3f}  Brier {report[cat]["brier_tree"]:.3f} vs {report[cat]["brier_base"]:.3f}')
    pickle.dump({'names': names, 'trees': trees}, open(os.path.join(OUT, 'cue_trees.pkl'), 'wb'))
    json.dump({'pool_size': len(ids), 'pool_ids': ids, 'report': report},
              open(os.path.join(OUT, 'cue_trees_report.json'), 'w'), indent=1)

if __name__ == '__main__':
    main()
