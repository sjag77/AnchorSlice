#!/usr/bin/env python3
"""Model-free properties of the revised slicer (reviewer issues 4, 11 and 12).

Uses a seeded random sample of 2,000 DIVE contracts disjoint from the 200 evaluated
ones (so category rates follow DIVE-wide prevalence), plus SmartBugs-curated and
DAppSCAN with every file forced through slicing.

  specificity   per category: contract-level tag rate on label-positive and
                label-negative contracts, candidate precision, blocks per contract;
                for the broad anchors named by Reviewer 3, how often each fires, how
                predictive it is, and on how many positives it is the only anchor
  sensitivity   window cap x padding grid: size, contract-level retention,
                statement-level retention on SmartBugs and DAppSCAN
  ablation      size and retention of each preprocessing stage on its own

    python3 revision_slicer_properties.py
"""
import csv, glob, json, os, random, re
from collections import defaultdict
import slice_r1 as S

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'data', 'external', 'dive_src')
OUT = os.path.join(HERE, 'results', 'revision', 'slicer_properties.json')
NEVER = re.compile(r'(?!x)x')


def sample_ids(n=2000, seed=2026):
    used = {r['contractID'] for r in json.load(open(os.path.join(
        HERE, 'results', 'exp200', 'final200', 'arm2_v5_slice2.json')))['records']}
    pool = sorted(f[:-4] for f in os.listdir(SRC) if f[:-4] not in used)
    ids = sorted(random.Random(seed).sample(pool, n), key=int)
    with open(os.path.join(HERE, 'results', 'revision', 'sample2000_ids.txt'), 'w') as f:
        f.write('\n'.join(ids) + '\n')
    return ids


def labels():
    with open(os.path.join(HERE, 'data', 'Labels', 'DIVE_Labels.csv')) as f:
        return {r['contractID']: {c: r[c] == '1' for c in S.LBL} for r in csv.DictReader(f)}


def statement_sets():
    """[(source, [(line, category)])] for SmartBugs and DAppSCAN"""
    import revision_dappscan_retention as D
    sb_root = os.path.join(HERE, 'data', 'external', 'smartbugs-curated')
    sbmap = {'reentrancy': 'Reentrancy', 'access_control': 'Access Control',
             'arithmetic': 'Arithmetic', 'unchecked_low_level_calls': 'Unchecked Return Values',
             'denial_of_service': 'DoS', 'bad_randomness': 'Bad Randomness',
             'front_running': 'Front Running', 'time_manipulation': 'Time manipulation'}
    sb = []
    for e in json.load(open(os.path.join(sb_root, 'vulnerabilities.json'))):
        items = [(n, sbmap[v['category']]) for v in e['vulnerabilities']
                 if v['category'] in sbmap for n in v['lines']]
        if items:
            sb.append((open(os.path.join(sb_root, e['path']), errors='ignore').read(), items))
    dp = []
    for jf in glob.glob(os.path.join(D.ROOT, 'DAppSCAN-source', 'SWCsource', '**', '*.json'),
                        recursive=True):
        try:
            j = json.load(open(jf, errors='ignore'))
        except Exception:
            continue
        sol = os.path.join(D.ROOT, j.get('filePath', ''))
        if not os.path.isfile(sol):
            continue
        src = open(sol, errors='ignore').read()
        L = S.strip_comments(src).split('\n')
        items = []
        for w in j.get('SWCs', []):
            m = re.search(r'SWC-(\d+)', w.get('category', ''))
            cat = D.SWC2DASP.get(m.group(1)) if m else None
            if not cat:
                continue
            code = [n for n in D.lines_of(w.get('lineNumber', '')) if 1 <= n <= len(L) and L[n - 1].strip()]
            if code:
                items.append((tuple(code), cat))
        if items:
            dp.append((src, items))
    return sb, dp


def sliced(src, cap, pad):
    r = S.slice_source(src, cap, pad)
    tagged = defaultdict(set)
    for a, b, t, _fs in r['blocks']:
        for k in range(a, b + 1):
            tagged[k].update(t)
    return r, S.kept_lines(r), tagged


def statement_retention(sets, cap, pad):
    ret = tag = n = 0
    for src, items in sets:
        _r, kept, tagged = sliced(src, cap, pad)
        for lines, cat in items:
            lines = lines if isinstance(lines, tuple) else (lines,)
            n += 1
            ret += any(x - 1 in kept for x in lines)
            tag += any(cat in tagged.get(x - 1, set()) for x in lines)
    return ret / n, tag / n, n


def contract_retention(srcs, lab, cap, pad):
    pos = defaultdict(int); hit = defaultdict(int); size = raw = 0
    for cid, src in srcs.items():
        out = S.render(src, cid, cap, pad)
        raw += len(src); size += len(out)
        whole = 'too small to slice' in out.split('\n', 1)[0]
        tags = {c for _a, _b, t, _f in S.slice_source(src, cap, pad)['blocks'] for c in t}
        for c in S.LBL:
            if lab[cid][c]:
                pos[c] += 1; hit[c] += whole or c in tags
    return {c: hit[c] / pos[c] for c in S.LBL if pos[c]}, size / raw


def specificity(srcs, lab):
    BROAD = {'DoS': {'.length': r'\.length', 'for/while loop': r'\bfor\s*\(|\bwhile\s*\('},
             'Front Running': {'approve(': r'\bapprove\s*\(', 'allowance': r'allowance'},
             'Access Control': {'require(msg.sender': r'require\s*\(\s*msg\.sender',
                                'state-mutating public function': S.MUTFN},
             'Arithmetic': {'any arithmetic operator': S.ANCHORS['Arithmetic'].pattern}}
    stat = {c: defaultdict(int) for c in S.LBL}
    broad = {c: {k: defaultdict(int) for k in v} for c, v in BROAD.items()}
    for cid, src in srcs.items():
        r = S.slice_source(src)
        L = r['lines']
        tags = defaultdict(int)
        for _a, _b, t, _f in r['blocks']:
            for c in t:
                tags[c] += 1
        for c in S.LBL:
            p = lab[cid][c]
            s = stat[c]
            s['pos' if p else 'neg'] += 1
            if tags[c]:
                s['tag_pos' if p else 'tag_neg'] += 1
            s['blocks'] += tags[c]
        code = [l for k, l in enumerate(L) if k not in r['collapsed']]
        for c, pats in BROAD.items():
            fired = {k: any(re.search(pt, l, re.I) for l in code) for k, pt in pats.items()}
            other = any(S.ANCHORS[c].search(re.sub('|'.join(pats.values()), ' ', l, flags=re.I))
                        for l in code)
            for k in pats:
                b = broad[c][k]
                if fired[k]:
                    b['fires'] += 1; b['fires_pos'] += lab[cid][c]
                    if lab[cid][c] and not other and not any(fired[o] for o in pats if o != k):
                        b['sole_anchor_on_positive'] += 1
    n = len(srcs)
    spec = {}
    for c in S.LBL:
        s = stat[c]
        spec[c] = {'prevalence': s['pos'] / n,
                   'tag_rate_positive': s['tag_pos'] / max(s['pos'], 1),
                   'false_candidate_rate': s['tag_neg'] / max(s['neg'], 1),
                   'candidate_precision': s['tag_pos'] / max(s['tag_pos'] + s['tag_neg'], 1),
                   'tagged_blocks_per_contract': s['blocks'] / n}
    for c, d in broad.items():
        spec[c]['broad'] = {k: {'fires_in': v['fires'] / n,
                                'precision': v['fires_pos'] / max(v['fires'], 1),
                                'sole_anchor_on_positive': v['sole_anchor_on_positive']}
                            for k, v in d.items()}
    return spec


def ablation(srcs, dp):
    """size and statement retention of each stage alone"""
    def comment_only(src):
        L = S.strip_comments(src).split('\n')
        return '\n'.join(l for l in L if l.strip()), {k for k, l in enumerate(L) if l.strip()}

    def libs_only(src):
        r = S.slice_source(src)
        L = r['lines']
        keep = {k for k, l in enumerate(L) if l.strip() and k not in r['collapsed']}
        stubs = [f'// [standard {n} omitted]' for _a, _b, n, isb in r['spans'] if isb]
        return '\n'.join(stubs + [L[k] for k in sorted(keep)]), keep

    def full(src):
        r = S.slice_source(src)
        return S.render(src, ''), S.kept_lines(r)

    def anchors_no_libs(src):
        saved = S.BOILERPLATE; S.BOILERPLATE = NEVER
        try:
            r = S.slice_source(src)
            return S.render(src, ''), S.kept_lines(r)
        finally:
            S.BOILERPLATE = saved

    def tag_free(src):
        out = S.render(src, '')
        out = re.sub(r'(// --- BLOCK \d+ \| src L\d+-\d+) \| candidates: [^\n]*', r'\1', out)
        return out, S.kept_lines(S.slice_source(src))

    variants = {'comments removed only': comment_only,
                'comments + verified library collapse': libs_only,
                'anchored windows, no library collapse': anchors_no_libs,
                'AnchorSlice (revised, full)': full,
                'AnchorSlice without category tags': tag_free}
    res = {}
    for name, fn in variants.items():
        raw = size = 0
        for src in srcs.values():
            out, _k = fn(src); raw += len(src); size += len(out)
        dr = dn = 0; draw = dsize = 0
        for src, items in dp:
            out, kept = fn(src); draw += len(src); dsize += len(out)
            for lines, _c in items:
                dn += 1; dr += any(x - 1 in kept for x in lines)
        res[name] = {'dive_size': size / raw, 'dappscan_size': dsize / draw,
                     'dappscan_statement_retention': dr / dn}
    return res


def main():
    ids = sample_ids()
    lab = labels()
    srcs = {i: open(os.path.join(SRC, i + '.sol'), errors='ignore').read() for i in ids}
    sb, dp = statement_sets()
    out = {'sample': len(ids)}

    print('== specificity (2,000-contract random DIVE sample)')
    spec = specificity(srcs, lab)
    print(f'{"category":26s}{"prev":>6s}{"tag|pos":>9s}{"tag|neg":>9s}{"cand.prec":>10s}{"blocks":>8s}')
    for c, v in spec.items():
        print(f'{c:26s}{v["prevalence"]:6.3f}{v["tag_rate_positive"]:9.3f}{v["false_candidate_rate"]:9.3f}'
              f'{v["candidate_precision"]:10.3f}{v["tagged_blocks_per_contract"]:8.1f}')
    for c, v in spec.items():
        for k, b in v.get('broad', {}).items():
            print(f'   broad anchor {c:15s} {k:32s} fires in {b["fires_in"]:.3f} of contracts, '
                  f'precision {b["precision"]:.3f}, sole anchor on {b["sole_anchor_on_positive"]} positives')
    out['specificity'] = spec

    print('\n== sensitivity: window cap x padding')
    print(f'{"cap":>4s}{"pad":>4s}{"DIVE size":>10s}{"min contract ret":>17s}'
          f'{"SmartBugs stmt":>15s}{"DAppSCAN stmt":>14s}{"DAppSCAN tag":>13s}')
    grid = {}
    for cap in (6, 8, 10, 14, 20):
        for pad in (1, 2, 3):
            ret, size = contract_retention(srcs, lab, cap, pad)
            sbr, _sbt, _ = statement_retention(sb, cap, pad)
            dpr, dpt, _ = statement_retention(dp, cap, pad)
            grid[f'{cap},{pad}'] = {'dive_size': size, 'min_contract_retention': min(ret.values()),
                                    'smartbugs_statement': sbr, 'dappscan_statement': dpr,
                                    'dappscan_correct_tag': dpt}
            print(f'{cap:4d}{pad:4d}{size:10.1%}{min(ret.values()):17.3f}{sbr:15.3f}{dpr:14.3f}{dpt:13.3f}')
    out['sensitivity'] = grid

    print('\n== stage ablation (size and statement-level retention)')
    abl = ablation(srcs, dp)
    for k, v in abl.items():
        print(f'  {k:42s} DIVE size {v["dive_size"]:6.1%}   DAppSCAN size {v["dappscan_size"]:6.1%}'
              f'   DAppSCAN statement retention {v["dappscan_statement_retention"]:.3f}')
    out['ablation'] = abl
    json.dump(out, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
