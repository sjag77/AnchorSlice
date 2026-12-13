#!/usr/bin/env python3
"""Dependence-based program-slicing baseline (reviewer issue 5, Reviewer 1 point 3).

A classic intraprocedural backward slice computed with Slither, the way slicing-based
vulnerability detectors build their inputs: slicing criteria are the security-
sensitive statements of each function (external calls, ether transfers, state-variable
writes, reads of block/tx/msg values); the slice adds every statement those criteria
depend on through data dependence within the function or through control dependence
(dominating conditions and require/assert guards). Function signatures and state-
variable declarations are always kept, as in AnchorSlice.

Requires compilation, so it is run on SmartBugs-curated (single-file contracts) with
the locally installed compilers; contracts that do not compile are reported.
Measured: size of the slice and how many annotated vulnerable lines it keeps,
against AnchorSlice on the same contracts.

    python3 revision_program_slicing.py
"""
import json, os, re, glob
from collections import defaultdict
import slice_r1 as S

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, 'data', 'external', 'smartbugs-curated')
OUT = os.path.join(HERE, 'results', 'revision', 'program_slicing.json')
ART = os.path.expanduser('~/.solc-select/artifacts')
MAP = {'reentrancy': 'Reentrancy', 'access_control': 'Access Control',
       'arithmetic': 'Arithmetic', 'unchecked_low_level_calls': 'Unchecked Return Values',
       'denial_of_service': 'DoS', 'bad_randomness': 'Bad Randomness',
       'front_running': 'Front Running', 'time_manipulation': 'Time manipulation'}


def installed():
    out = {}
    for d in glob.glob(os.path.join(ART, 'solc-*')):
        v = os.path.basename(d)[5:]
        b = os.path.join(d, f'solc-{v}')
        if os.path.isfile(b):
            out[v] = b
    return out


def pick(src, comp):
    m = re.search(r'pragma\s+solidity\s*([^;]+);', src)
    if not m:
        return None
    spec = m.group(1).strip()
    nums = re.findall(r'(\d+)\.(\d+)\.(\d+)', spec)
    if not nums:
        return None
    major, minor, patch = map(int, nums[0])
    exact = not re.search(r'[\^>~<]', spec)
    cands = sorted((tuple(map(int, v.split('.'))), v) for v in comp)
    for t, v in cands:
        if exact and t == (major, minor, patch):
            return v
        if not exact and t[0] == major and t[1] == minor and t[2] >= patch:
            return v
    return None


def criteria(node):
    from slither.slithir.operations import (HighLevelCall, LowLevelCall, Send, Transfer)
    if any(isinstance(ir, (HighLevelCall, LowLevelCall, Send, Transfer)) for ir in node.irs):
        return True
    if node.state_variables_written:
        return True
    names = {getattr(v, 'name', '') for v in node.solidity_variables_read}
    return any(n.startswith(('block.', 'tx.', 'msg.')) or n in ('now', 'this') for n in names)


def backward_slice(fn):
    from slither.core.cfg.node import NodeType
    global LOOP_NODES
    LOOP_NODES = {NodeType.IFLOOP, NodeType.STARTLOOP}
    nodes = list(fn.nodes)
    writers = defaultdict(list)
    for n in nodes:
        for v in n.variables_written:
            writers[v].append(n)
    keep, work = set(), [n for n in nodes if criteria(n)]
    while work:
        n = work.pop()
        if n in keep:
            continue
        keep.add(n)
        for v in n.variables_read:                       # data dependence
            work.extend(w for w in writers.get(v, []) if w not in keep)
        for d in n.dominators:                           # control dependence
            if d is n or d in keep:
                continue
            if d.contains_if() or d.contains_require_or_assert() or d.type in LOOP_NODES:
                work.append(d)
    return keep


def slice_lines(path, solc):
    from slither import Slither
    sl = Slither(path, solc=solc)
    lines = set()
    for c in sl.contracts:
        for v in c.state_variables_declared:
            lines.update(v.source_mapping.lines)
        for fn in c.functions_and_modifiers_declared:
            sm = fn.source_mapping.lines
            if sm:
                lines.add(sm[0])                         # signature line
            for n in backward_slice(fn):
                lines.update(n.source_mapping.lines)
    return lines


def main():
    comp = installed()
    vul = json.load(open(os.path.join(ROOT, 'vulnerabilities.json')))
    stat = {'compiled': 0, 'failed': 0, 'no_compiler': 0}
    res = {m: {'raw': 0, 'size': 0, 'n': 0, 'ret': 0} for m in ('program slicing', 'AnchorSlice')}
    per = []
    for e in vul:
        items = [(n, MAP[v['category']]) for v in e['vulnerabilities'] if v['category'] in MAP
                 for n in v['lines']]
        if not items:
            continue
        path = os.path.join(ROOT, e['path'])
        src = open(path, errors='ignore').read()
        v = pick(src, comp)
        if not v:
            stat['no_compiler'] += 1
            continue
        try:
            ps = slice_lines(path, comp[v])
        except Exception:
            stat['failed'] += 1
            continue
        stat['compiled'] += 1
        L = src.split('\n')
        bare = sum(len(l) + 1 for l in S.strip_comments(src).split('\n') if l.strip())
        ps_size = sum(len(L[k - 1]) + 1 for k in ps if 1 <= k <= len(L) and L[k - 1].strip())
        r = S.slice_source(src)
        kept = S.kept_lines(r)
        as_size = len(S.render(src, ''))        # forced: the slice itself, not the small-file guard
        as_size = len('\n'.join(r['lines'][k] for k in sorted(kept) if r['lines'][k].strip()))
        for name, keepset, size in (('program slicing', {k - 1 for k in ps}, ps_size),
                                    ('AnchorSlice', kept, as_size)):
            d = res[name]; d['raw'] += bare; d['size'] += size
            for n, _c in items:
                d['n'] += 1; d['ret'] += (n - 1) in keepset
        per.append({'contract': e['path'], 'solc': v,
                    'missed_by_slicing': [n for n, _c in items if n not in ps]})
    print(f'SmartBugs-curated contracts: compiled {stat["compiled"]}, failed {stat["failed"]}, '
          f'no installed compiler {stat["no_compiler"]}')
    print(f'{"method":18s}{"size":>8s}{"vulnerable lines kept":>24s}')
    for k, d in res.items():
        print(f'{k:18s}{d["size"]/d["raw"]:8.1%}{d["ret"]/d["n"]:17.3f} (n={d["n"]})')
    json.dump({'status': stat, 'results': res, 'per_contract': per}, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
