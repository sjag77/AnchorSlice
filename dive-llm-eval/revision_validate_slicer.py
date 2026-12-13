#!/usr/bin/env python3
"""Compare the frozen slicer (slice2_exp200) with the revised one (slice_r1) on the
200-contract DIVE sample: contract-level category retention, size, library collapse.

    python3 revision_validate_slicer.py
"""
import csv, glob, json, os
from collections import Counter
import slice2_exp200 as OLD
import slice_r1 as NEW

HERE = os.path.dirname(os.path.abspath(__file__))
RECS = os.path.join(HERE, 'results', 'exp200', 'final200', 'arm2_v5_slice2.json')


def sources():
    ids = {r['contractID'] for r in json.load(open(RECS))['records']}
    out = {}
    for d in ('src50', 'src20new', 'src130', 'src200new'):
        for p in glob.glob(os.path.join(HERE, 'data', d, '*.sol')):
            i = os.path.basename(p)[:-4]
            if i in ids and i not in out:
                out[i] = open(p, errors='ignore').read()
    return out


def labels():
    with open(os.path.join(HERE, 'data', 'Labels', 'DIVE_Labels.csv')) as f:
        return {r['contractID']: r for r in csv.DictReader(f)}


def stats(S, src, cid, lab):
    r = S.slice_source(src)
    out = S.render(src, cid)
    whole = 'too small to slice' in out.split('\n', 1)[0]
    tags = {c for _a, _b, t, _f in r['blocks'] for c in t}
    ret = {c: (whole or c in tags) for c in S.LBL if lab[c] == '1'}
    libs = [(n, isb) for _a, _b, n, isb in r['spans']]
    return ret, len(out), whole, libs


def main():
    src, lab = sources(), labels()
    tot = {'old': Counter(), 'new': Counter()}
    size = {'old': 0, 'new': 0}; raw = 0
    whole = {'old': 0, 'new': 0}
    rejected = []
    for cid, s in src.items():
        raw += len(s)
        for tag, S in (('old', OLD), ('new', NEW)):
            ret, n, w, libs = stats(S, s, cid, lab[cid])
            size[tag] += n; whole[tag] += w
            for c, ok in ret.items():
                tot[tag][(c, 'pos')] += 1; tot[tag][(c, 'ret')] += ok
        old_l = {n for n, isb in stats(OLD, s, cid, lab[cid])[3] if isb}
        new_l = {n for n, isb in stats(NEW, s, cid, lab[cid])[3] if isb}
        rejected += [(cid, n) for n in old_l - new_l]
    print(f'{"category":26s}{"positives":>10s}{"frozen":>9s}{"revised":>9s}')
    for c in OLD.LBL:
        p = tot['old'][(c, 'pos')]
        print(f'{c:26s}{p:10d}{tot["old"][(c,"ret")]/p:9.3f}{tot["new"][(c,"ret")]/p:9.3f}')
    for t in ('old', 'new'):
        print(f'{t}: slice/source chars {size[t]/raw:.1%}, sent whole {whole[t]}')
    print(f'\nlibrary units no longer collapsed (failed implementation check): {len(rejected)}')
    for name, n in Counter(n for _c, n in rejected).most_common():
        print(f'  {name:24s} {n}')


if __name__ == '__main__':
    main()
