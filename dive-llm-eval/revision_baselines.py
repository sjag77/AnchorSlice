#!/usr/bin/env python3
"""Model-free comparison with input-reduction baselines at matched size (issue 5).

On DAppSCAN files (audited vulnerable lines) every method reduces the same source,
and we measure how much of the source it keeps and how many audited findings keep
their vulnerable statement:
  AnchorSlice        revised slicer, every file forced through slicing
  LLMLingua-2        task-agnostic prompt compression (xlm-roberta-large, MeetingBank),
                     at the token rate AnchorSlice reaches on the same file
LLMLingua-2 keeps or drops individual words, so for it a statement is scored three
ways: every word kept; every word except pure punctuation ( ; { } ( ) , [ ] ) kept
(the main measure); at least half of its words kept. AnchorSlice keeps whole lines,
so the three coincide for it.

Run with the isolated environment that holds torch / llmlingua:
    data/external/venv-llmlingua/bin/python revision_baselines.py [--files 300]
"""
import argparse, glob, json, os, random, re, time
import slice_r1 as S
import revision_dappscan_retention as D

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'results', 'revision', 'baselines.json')


def load_dappscan(nfiles, seed=7):
    files = []
    for jf in sorted(glob.glob(os.path.join(D.ROOT, 'DAppSCAN-source', 'SWCsource', '**', '*.json'),
                               recursive=True)):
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
            if not m or m.group(1) not in D.SWC2DASP:
                continue
            code = [n for n in D.lines_of(w.get('lineNumber', '')) if 1 <= n <= len(L) and L[n - 1].strip()]
            if code:
                items.append(code)
        if items:
            files.append((src, items))
    random.Random(seed).shuffle(files)
    return files[:nfiles]


def anchorslice(src):
    r = S.slice_source(src)
    kept = S.kept_lines(r)
    return kept, len(S.render(src, ''))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--files', type=int, default=300)
    ap.add_argument('--no-lingua', action='store_true')
    a = ap.parse_args()
    files = load_dappscan(a.files)
    comp = None
    if not a.no_lingua:
        from llmlingua import PromptCompressor
        comp = PromptCompressor(model_name='microsoft/llmlingua-2-xlm-roberta-large-meetingbank',
                                use_llmlingua2=True, device_map='cpu')
    res = {k: {'raw': 0, 'size': 0, 'n': 0, 'ret': 0, 'ret50': 0}
           for k in ('AnchorSlice', 'LLMLingua-2')}
    for d in res.values():
        d['ret_content'] = 0
    t0 = time.time()
    for fi, (src, items) in enumerate(files):
        L = S.strip_comments(src).split('\n')
        bare = '\n'.join(l for l in L if l.strip())
        kept_a, size_a = anchorslice(src)
        rate = min(1.0, size_a / max(len(bare), 1))
        outs = {'AnchorSlice': (kept_a, size_a, None, None)}
        if comp is not None:
            # compress line by line so every word keeps its line of origin
            nz = [k for k, l in enumerate(L) if l.strip()]
            r = comp.compress_prompt('\n'.join(L[k] for k in nz), rate=rate,
                                     force_tokens=['\n'], return_word_label=True)
            labelled = r['fn_labeled_original_prompt']
            # entries "word label" joined by "\t\t|\t\t"; the forced newline is its own word
            line_i, frac = 0, {k: [0, 0] for k in nz}
            content = {k: [0, 0] for k in nz}
            for entry in labelled.split('\t\t|\t\t'):
                if ' ' not in entry:
                    continue
                word, lab = entry.rsplit(' ', 1)
                for piece in word.split('\n')[:-1]:      # a word may end a line
                    line_i += 1
                word = word.split('\n')[-1]
                if not word.strip() or line_i >= len(nz):
                    continue
                frac[nz[line_i]][0] += lab == '1'; frac[nz[line_i]][1] += 1
                if word.strip(';{}(),[] '):
                    content[nz[line_i]][0] += lab == '1'; content[nz[line_i]][1] += 1
            full = {k for k, (x, n) in frac.items() if n and x == n}
            half = {k for k, (x, n) in frac.items() if n and x / n >= 0.5}
            cont = {k for k, (x, n) in content.items() if n and x == n}
            outs['LLMLingua-2'] = (full, len(r['compressed_prompt']), half, cont)
        for name, (kept, size, half, cont) in outs.items():
            d = res[name]
            d['raw'] += len(bare); d['size'] += size
            for lines in items:
                d['n'] += 1
                d['ret'] += any(x - 1 in kept for x in lines)
                d['ret50'] += any(x - 1 in (half if half is not None else kept) for x in lines)
                d['ret_content'] += any(x - 1 in (cont if cont is not None else kept) for x in lines)
        if comp is not None and fi % 25 == 24:
            print(f'  {fi+1} files, {time.time()-t0:.0f}s', flush=True)
    print(f'\n{len(files)} DAppSCAN files, {res["AnchorSlice"]["n"]} audited findings')
    print(f'{"method":14s}{"size":>8s}{"all words":>11s}{"all but punctuation":>21s}{">=50% words":>13s}')
    for k, d in res.items():
        if not d['n']:
            continue
        print(f'{k:14s}{d["size"]/d["raw"]:8.1%}{d["ret"]/d["n"]:11.3f}{d["ret_content"]/d["n"]:21.3f}'
              f'{d["ret50"]/d["n"]:13.3f}')
    json.dump({'files': len(files), 'results': res}, open(OUT, 'w'), indent=1)


if __name__ == '__main__':
    main()
