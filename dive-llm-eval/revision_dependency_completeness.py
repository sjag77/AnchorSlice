#!/usr/bin/env python3
"""Dependency completeness of retained vulnerable statements (revision, issues 1 and 10).

For every annotated vulnerable line that the slicer retains in a file it actually
slices, find, lexically, what a reviewer needs to judge that line and check whether it
is in the slice as well:
  signature   the enclosing function's signature
  modifiers   each modifier applied to that function: definition present in the slice
  state vars  each state variable the line reads or writes: declaration present
  callees     each function of the same file that the line calls: definition present
"Present" means the definition's opening line is in the slice; "body" means every line
of it is.

    python3 revision_dependency_completeness.py
"""
import glob, json, os, re
from collections import defaultdict
import slice_r1 as S

HERE = os.path.dirname(os.path.abspath(__file__))
IDENT = re.compile(r'\b[A-Za-z_]\w*\b')
KEYW = set('''if else for while do return require assert revert emit new delete true false
this msg tx block abi address uint uint256 int int256 bool bytes bytes32 string mapping memory
storage calldata public private internal external view pure payable returns function modifier
event struct enum constant immutable override virtual super now'''.split())


def structure(lines):
    fns = S.functions(lines)
    mods, defs = {}, {}
    for fs, fe, sig in fns:
        m = re.match(r'\s*(modifier|function)\s+(\w+)', sig)
        if m:
            (mods if m.group(1) == 'modifier' else defs).setdefault(m.group(2), (fs, fe))
    in_fn = set()
    for fs, fe, _ in fns:
        in_fn.update(range(fs, fe + 1))
    state = {}
    for k, l in enumerate(lines):
        if k in in_fn or not l.strip():
            continue
        m = re.match(r'\s*(mapping\s*\(.*\)|[A-Za-z_]\w*(\[\w*\])*)\s+'
                     r'((public|private|internal|constant|immutable|override)\s+)*(\w+)\s*(=|;)', l)
        if m and m.group(5) not in KEYW:
            state.setdefault(m.group(5), k)
    return fns, mods, defs, state


def analyse(src, lines_1based):
    r = S.slice_source(src)
    L = r['lines']
    if 'too small to slice' in S.render(src, '').split('\n', 1)[0]:
        return None                               # whole file sent: trivially complete
    kept = set(r['header']) | set(r.get('context', []))
    for a, b, _t, fs in r['blocks']:
        kept.update(range(a, b + 1)); kept.add(fs)
    fns, mods, defs, state = structure(L)
    res = []
    for n in lines_1based:
        k = n - 1
        if k not in kept or not L[k].strip():
            continue
        enc = next(((fs, fe, sig) for fs, fe, sig in fns if fs <= k <= fe), None)
        rec = {'signature': None, 'modifiers': [], 'state': [], 'callees': []}
        if enc:
            fs, fe, sig = enc
            rec['signature'] = fs in kept
            head = sig.split('{')[0]
            for name in set(IDENT.findall(head)) & set(mods):
                a, b = mods[name]
                rec['modifiers'].append((a in kept, all(x in kept for x in range(a, b + 1))))
        toks = set(IDENT.findall(L[k]))
        for v in toks & set(state):
            rec['state'].append(state[v] in kept)
        for name in set(re.findall(r'\b([A-Za-z_]\w*)\s*\(', L[k])) & set(defs):
            a, b = defs[name]
            if enc and a == enc[0]:
                continue
            rec['callees'].append((a in kept, all(x in kept for x in range(a, b + 1))))
        res.append(rec)
    return res


def summarise(name, recs):
    sig = [r['signature'] for r in recs if r['signature'] is not None]
    mod = [m for r in recs for m in r['modifiers']]
    st = [s for r in recs for s in r['state']]
    cal = [c for r in recs for c in r['callees']]
    def pct(xs, i=None):
        xs = [x[i] if i is not None else x for x in xs]
        return f'{sum(xs)/len(xs):.3f} (n={len(xs)})' if xs else 'n/a'
    print(f'\n== {name}: {len(recs)} retained vulnerable lines in sliced files')
    print(f'  enclosing signature present : {pct(sig)}')
    print(f'  applied modifier, header    : {pct(mod, 0)}   full body: {pct(mod, 1)}')
    print(f'  state variable declaration  : {pct(st)}')
    print(f'  called function, header     : {pct(cal, 0)}   full body: {pct(cal, 1)}')
    return {'n': len(recs), 'signature': sig, 'modifiers': mod, 'state': st, 'callees': cal}


def main():
    out = {}
    # SmartBugs-curated, every contract forced through slicing
    root = os.path.join(HERE, 'data', 'external', 'smartbugs-curated')
    recs = []
    for e in json.load(open(os.path.join(root, 'vulnerabilities.json'))):
        src = open(os.path.join(root, e['path']), errors='ignore').read()
        lines = [n for v in e['vulnerabilities'] for n in v['lines']]
        r = S.slice_source(src); L = r['lines']
        kept = set(r['header']) | set(r.get('context', []))
        for a, b, _t, fs in r['blocks']:
            kept.update(range(a, b + 1)); kept.add(fs)
        fns, mods, defs, state = structure(L)
        for n in lines:
            k = n - 1
            if k not in kept or not L[k].strip():
                continue
            enc = next(((fs, fe, sig) for fs, fe, sig in fns if fs <= k <= fe), None)
            rec = {'signature': None, 'modifiers': [], 'state': [], 'callees': []}
            if enc:
                rec['signature'] = enc[0] in kept
                for name in set(IDENT.findall(enc[2].split('{')[0])) & set(mods):
                    a, b = mods[name]
                    rec['modifiers'].append((a in kept, all(x in kept for x in range(a, b + 1))))
            for v in set(IDENT.findall(L[k])) & set(state):
                rec['state'].append(state[v] in kept)
            for name in set(re.findall(r'\b([A-Za-z_]\w*)\s*\(', L[k])) & set(defs):
                a, b = defs[name]
                if enc and a == enc[0]:
                    continue
                rec['callees'].append((a in kept, all(x in kept for x in range(a, b + 1))))
            recs.append(rec)
    out['smartbugs_forced'] = summarise('SmartBugs-curated (forced slicing)', recs)

    # DAppSCAN, normal slicing (small files are sent whole and are skipped here)
    import revision_dappscan_retention as D
    recs = []
    for jf in glob.glob(os.path.join(D.ROOT, 'DAppSCAN-source', 'SWCsource', '**', '*.json'),
                        recursive=True):
        try:
            j = json.load(open(jf, errors='ignore'))
        except Exception:
            continue
        sol = os.path.join(D.ROOT, j.get('filePath', ''))
        if not os.path.isfile(sol):
            continue
        lines = []
        for w in j.get('SWCs', []):
            m = re.search(r'SWC-(\d+)', w.get('category', ''))
            if m and m.group(1) in D.SWC2DASP:
                lines += D.lines_of(w.get('lineNumber', ''))
        if lines:
            res = analyse(open(sol, errors='ignore').read(), sorted(set(lines)))
            if res:
                recs += res
    out['dappscan'] = summarise('DAppSCAN-source (normal slicing)', recs)
    json.dump(out, open(os.path.join(HERE, 'results', 'revision', 'dependency_completeness.json'), 'w'))


if __name__ == '__main__':
    main()
