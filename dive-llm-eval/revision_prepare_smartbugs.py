#!/usr/bin/env python3
"""Samples for detection on SmartBugs-curated, whose labels come from people (Reviewers 1-3).

143 contracts with hand-annotated vulnerable lines in DASP categories 1-8. Contract-level label:
a category is positive when the contract carries an annotated line of it. The annotation lists the
fault each contract was collected for, not every fault it may contain, so a negative cell is
'not annotated' rather than 'verified clean': recall per category is the primary measure here.

SmartBugs-curated marks its faults in comments (an @vulnerable_at_lines header and
'// <yes> <report> CATEGORY' lines), which would hand the answer to the detector. All comments are
therefore removed from every source, for every arm, with line structure preserved; contract and
function names are left untouched, which is a residual hint we report as a limitation.

    python3 revision_prepare_smartbugs.py   -> results/revision/humanaudited/smartbugs_samples.json
"""
import json, os
import slice_r1 as S
from revision_smartbugs_retention import ROOT, MAP

H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, 'results', 'revision', 'humanaudited', 'smartbugs_samples.json')
DASP = ['Reentrancy', 'Access Control', 'Arithmetic', 'Unchecked Return Values', 'DoS',
        'Bad Randomness', 'Front Running', 'Time manipulation']
samples = []
for e in json.load(open(os.path.join(ROOT, 'vulnerabilities.json'))):
    cats = {MAP[v['category']] for v in e['vulnerabilities'] if v['category'] in MAP}
    if not cats:
        continue
    src = S.strip_comments(open(os.path.join(ROOT, e['path']), errors='ignore').read())
    assert '<yes>' not in src and 'vulnerable_at' not in src
    cid = 'sb_' + e['path'].split('/', 1)[1].replace('/', '__').removesuffix('.sol')
    samples.append({'contractID': cid, 'source': src, 'source_chars': len(src), 'truncated': False,
                    'ground_truth': {c: int(c in cats) for c in DASP}, 'path': e['path']})
json.dump({'dasp': DASP, 'samples': samples,
           'note': 'SmartBugs-curated; all comments removed (they contain the annotations); '
                   'negatives are unannotated, not verified clean'}, open(OUT, 'w'), indent=1)
pos = {c: sum(s['ground_truth'][c] for s in samples) for c in DASP}
print(len(samples), 'contracts;', pos)
