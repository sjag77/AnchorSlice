#!/usr/bin/env python3
"""Build the browsable index of every detector run in this repository.

    python3 build_run_browser.py

Writes
  ../docs/index.html          a static page (open it directly, or serve docs/ with GitHub Pages)
  ../docs/data/manifest.js    one row per run (metadata and scores)
  ../docs/data/run_<id>.js    per-contract records of each run (labels, predictions, reasons, cost)
  results/RUNS.md             the same catalogue as a Markdown table, readable on GitHub

Nothing under results/ is modified except RUNS.md. Run files are read, never rewritten.
"""
import json, os, statistics
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, 'results')
DOCS = os.path.join(H, '..', 'docs'); os.makedirs(os.path.join(DOCS, 'data'), exist_ok=True)
CATS = ['Reentrancy', 'Access Control', 'Arithmetic', 'Unchecked Return Values', 'DoS',
        'Bad Randomness', 'Front Running', 'Time manipulation']
HELD = set(open(os.path.join(R, 'exp200/selected_ids_130.txt')).read().split())

# (file, group, name, input, role) -- groups in the order they are shown
CATALOG = [
 ('revision/ablation/step4_anchorslice.json', 'Paper: detection (200 contracts)', 'AnchorSlice',
  'tagged slice + corpus cues (slice_r2.py), decision rules', 'Tables 7-9, Figs. 3-4: the proposed method'),
 ('revision/ablation/step2_libraries.json', 'Paper: detection (200 contracts)', 'Cleanup',
  'comments removed + verified library collapse (abl2_libraries.py), decision rules', 'Tables 7-9: token saving without anchoring'),
 ('exp200/final200/armB_full_cal5.json', 'Paper: detection (200 contracts)', 'Arm B',
  'complete source, decision rules', 'Tables 7-9: effect of the decision rules'),
 ('exp200/final200/arm1_simple_full.json', 'Paper: detection (200 contracts)', 'Arm A',
  'complete source, one-line instruction', 'Tables 7-9: ordinary practice'),
 ('exp200/final200/arm2_v5_slice2.json', 'Paper: detection (200 contracts)', 'Original slicer',
  'tagged slice of the original submission (slice2_exp200.py), no cues, decision rules', 'Table 8 note: tags without cues'),
 ('revision/opensource/qwen25coder7b_anchorslice_130.json', 'Open-weight detector (130 held-out contracts)', 'AnchorSlice with Qwen2.5-Coder 7B (local)', 'tagged slice + corpus cues, decision rules; Qwen2.5-Coder-7B-Instruct Q4_K_M via Ollama, temperature 0', 'Section IV-M, Table 11'),
 ('revision/sonnet/sonnet_anchorslice.json', 'Second detector (200 contracts)', 'AnchorSlice with Claude Sonnet 5', 'tagged slice + corpus cues (slice_r2.py), decision rules; detector claude-sonnet-5', 'Section IV-M, Table 11'),
 ('revision/humanaudited/smartbugs_anchorslice.json', 'Human-annotated contracts (SmartBugs-curated)', 'AnchorSlice on SmartBugs-curated', '139 contracts, comments removed; one annotated fault per contract (score by recall)', 'Section IV-L'),
 ('revision/repeats/anchorslice_run2.json', 'Repeated runs (200 contracts)', 'AnchorSlice, run 2', 'tagged slice + corpus cues (slice_r2.py), decision rules', 'Section IV-K, Table 10'),
 ('revision/repeats/anchorslice_run3.json', 'Repeated runs (200 contracts)', 'AnchorSlice, run 3', 'tagged slice + corpus cues (slice_r2.py), decision rules', 'Section IV-K, Table 10'),
 ('revision/repeats/cleanup_run2.json', 'Repeated runs (200 contracts)', 'Cleanup, run 2', 'comments removed + verified library collapse, decision rules', 'Section IV-K, Table 10'),
 ('revision/repeats/cleanup_run3.json', 'Repeated runs (200 contracts)', 'Cleanup, run 3', 'comments removed + verified library collapse, decision rules', 'Section IV-K, Table 10'),
 ('revision/calibration/round_1/tune_slice_r2.json', 'Cue calibration (frozen before the 200 run)', 'Round 1 tune: AnchorSlice r2', '8 contracts outside every evaluation set', 'Section III-G'),
 ('revision/calibration/round_1/tune_abl2_libraries.json', 'Cue calibration (frozen before the 200 run)', 'Round 1 tune: Cleanup', '8 contracts outside every evaluation set', 'Section III-G'),
 ('revision/calibration/round_1/check_slice_r2.json', 'Cue calibration (frozen before the 200 run)', 'Round 1 check: AnchorSlice r2', '8 worst development contracts (none held out)', 'Section III-G'),
 ('revision/calibration/round_1/check_abl2_libraries.json', 'Cue calibration (frozen before the 200 run)', 'Round 1 check: Cleanup', '8 worst development contracts (none held out)', 'Section III-G'),
 ('revision/calibration/round_0/tune_slice_r1.json', 'Cue calibration (frozen before the 200 run)', 'Round 0 tune: revised slicer, no cues', '8 contracts outside every evaluation set', 'baseline of the calibration'),
 ('revision/calibration/round_0/tune_abl2_libraries.json', 'Cue calibration (frozen before the 200 run)', 'Round 0 tune: Cleanup', '8 contracts outside every evaluation set', 'baseline of the calibration'),
 ('revision/calibration/round_0/check_slice_r1.json', 'Cue calibration (frozen before the 200 run)', 'Round 0 check: revised slicer, no cues', '8 worst development contracts', 'baseline of the calibration'),
 ('revision/calibration/round_0/check_abl2_libraries.json', 'Cue calibration (frozen before the 200 run)', 'Round 0 check: Cleanup', '8 worst development contracts', 'baseline of the calibration'),
 ('exp70/merged70/results_70_opus_full.json', 'Development (70 contracts)', 'Complete source', 'complete source, early rules', 'development of anchors and rules'),
 ('exp70/merged70/results_70_opus_sliced.json', 'Development (70 contracts)', 'Early slice', 'first slicer, early rules', 'development of anchors and rules'),
 ('exploration/v4/slice2_cal4_70.json', 'Development (70 contracts)', 'slice2 + rules v4', 'slice2, rules v4', 'development of the rules'),
 ('exp70/results_50_calibrated.json', 'Development (70 contracts)', 'Round 1 (50): complete source', 'complete source, early rules', 'first sampling round'),
 ('exp70/results_50_sliced.json', 'Development (70 contracts)', 'Round 1 (50): slice', 'first slicer, early rules', 'first sampling round'),
 ('exp70/opus20/results_20_opus_full.json', 'Development (70 contracts)', 'Round 2 (20): complete source', 'complete source, early rules', 'second sampling round'),
 ('exp70/opus20/results_20_opus_sliced.json', 'Development (70 contracts)', 'Round 2 (20): slice', 'first slicer, early rules', 'second sampling round'),
 ('exploration/v5/br_test.json', 'Exploration (rule versions)', 'Rules v5 check', 'slice2, rules v5', 'bad-randomness rule check'),
 ('exploration/v4/full_cal4.json', 'Exploration (rule versions)', 'Rules v4: complete source', 'complete source', ''),
 ('exploration/v4/slice2_cal4.json', 'Exploration (rule versions)', 'Rules v4: slice', 'slice2', ''),
 ('exploration/v3/full_cal3.json', 'Exploration (rule versions)', 'Rules v3: complete source', 'complete source', ''),
 ('exploration/v3/slice2_cal3.json', 'Exploration (rule versions)', 'Rules v3: slice', 'slice2', ''),
 ('exploration/v2/full_cal2.json', 'Exploration (rule versions)', 'Rules v2: complete source', 'complete source', ''),
 ('exploration/v2/slice2_cal2.json', 'Exploration (rule versions)', 'Rules v2: slice', 'slice2', ''),
 ('exploration/v2/var1.json', 'Exploration (rule versions)', 'Repeat 1 (same configuration)', 'complete source', 'run-to-run spread (Section V)'),
 ('exploration/v2/var2.json', 'Exploration (rule versions)', 'Repeat 2 (same configuration)', 'complete source', 'run-to-run spread (Section V)'),
 ('exploration/v2/var3.json', 'Exploration (rule versions)', 'Repeat 3 (same configuration)', 'complete source', 'run-to-run spread (Section V)'),
 ('exploration/sonnet/results_50_sonnet_full.json', 'Exploration (other detectors, early)', 'Sonnet: complete source', 'complete source, early rules', ''),
 ('exploration/sonnet/results_50_sonnet_sliced.json', 'Exploration (other detectors, early)', 'Sonnet: slice', 'first slicer, early rules', ''),
 ('exploration/sonnet/results_cover_sonnet_full.json', 'Exploration (other detectors, early)', 'Sonnet cover: complete source', 'complete source', ''),
 ('exploration/sonnet/results_cover_sonnet_sliced.json', 'Exploration (other detectors, early)', 'Sonnet cover: slice', 'first slicer', ''),
 ('pilot/results.json', 'Pilot', 'Opus, 10 contracts', 'complete source', 'first pilot'),
 ('pilot/results_fable.json', 'Pilot', 'Fable, 10 contracts', 'complete source', 'first pilot'),
 ('pilot/results_cover_opus.json', 'Pilot', 'Opus cover: examples prompt', 'complete source', ''),
 ('pilot/results_cover_opus_brief.json', 'Pilot', 'Opus cover: brief prompt', 'complete source', ''),
 ('pilot/results_cover_calibrated.json', 'Pilot', 'Opus cover: calibrated prompt', 'complete source', ''),
]


def score(recs):
    tp = {c: 0 for c in CATS}; fp = dict(tp); fn = dict(tp); tn = dict(tp)
    for r in recs:
        for c in CATS:
            g, p = int(r['ground_truth'][c]), int(r['prediction'].get(c, 0))
            tp[c] += g and p; fp[c] += p and not g; fn[c] += g and not p; tn[c] += (not g) and (not p)
    T, F, N = sum(tp.values()), sum(fp.values()), sum(fn.values())
    f1 = lambda t, f, n: 2 * t / (2 * t + f + n) if t + f + n else None
    cat = {c: {'tp': tp[c], 'fp': fp[c], 'fn': fn[c], 'tn': tn[c], 'f1': f1(tp[c], fp[c], fn[c])} for c in CATS}
    macro = [v['f1'] or 0.0 for v in cat.values()]
    cells = len(recs) * len(CATS)
    return {'micro_f1': f1(T, F, N), 'macro_f1': sum(macro) / len(macro),
            'precision': T / (T + F) if T + F else None, 'recall': T / (T + N) if T + N else None,
            'agreement': (cells - F - N) / cells if cells else None,
            'exact': sum(all(int(r['ground_truth'][c]) == int(r['prediction'].get(c, 0)) for c in CATS) for r in recs),
            'per_category': cat}


manifest, md = [], []
for i, (f, group, name, inp, role) in enumerate(CATALOG):
    path = os.path.join(R, f)
    d = json.load(open(path)); s = d.get('summary', {})
    recs = [r for r in d['records'] if 'prediction' in r]
    rid = f'r{i:02d}'
    sc = score(recs)
    tok = [r.get('usage', {}).get('total_tokens') for r in recs if r.get('usage')]
    usd = [r.get('cost_usd') for r in recs if r.get('cost_usd') is not None]
    sec = [r.get('wall_seconds') for r in recs if r.get('wall_seconds') is not None]
    row = {'id': rid, 'file': 'dive-llm-eval/results/' + f, 'group': group, 'name': name, 'input': inp,
           'role': role, 'model': s.get('model'), 'prompt': s.get('prompt_variant'), 'n': len(recs),
           'failed': len(d['records']) - len(recs),
           'tokens': statistics.mean(tok) if tok else None, 'usd': sum(usd) if usd else None,
           'usd_per': statistics.mean(usd) if usd else None, 'sec': statistics.mean(sec) if sec else None,
           'held': sum(r['contractID'] in HELD for r in recs), **{k: v for k, v in sc.items() if k != 'per_category'}}
    manifest.append(row)
    out = {'meta': row, 'per_category': sc['per_category'], 'records': [{
        'id': r['contractID'], 'held': r['contractID'] in HELD, 'chars': r.get('source_chars'),
        'gt': [int(r['ground_truth'][c]) for c in CATS], 'pred': [int(r['prediction'].get(c, 0)) for c in CATS],
        'conf': [r.get('confidence', {}).get(c) for c in CATS], 'reasons': r.get('reasons', {}),
        'tokens': (r.get('usage') or {}).get('total_tokens'), 'usd': r.get('cost_usd'), 'sec': r.get('wall_seconds')}
        for r in recs]}
    with open(os.path.join(DOCS, 'data', f'run_{rid}.js'), 'w') as fh:
        fh.write('window.RUN=window.RUN||{};window.RUN["%s"]=' % rid + json.dumps(out, separators=(',', ':')) + ';\n')
    fmt = lambda x, p='{:.3f}': '' if x is None else p.format(x)
    md.append(f"| {group} | {name} | {row['n']} | {inp} | {fmt(row['micro_f1'])} | {fmt(row['macro_f1'])} | "
              f"{fmt(row['agreement'])} | {fmt(row['tokens'], '{:,.0f}')} | {fmt(row['usd'], '${:.2f}')} | [{os.path.basename(f)}]({f}) |")

stats = json.load(open(os.path.join(R, 'revision/ablation/statistics_4arms.json')))
with open(os.path.join(DOCS, 'data', 'manifest.js'), 'w') as fh:
    fh.write('window.MANIFEST=' + json.dumps({'cats': CATS, 'runs': manifest,
             'stats': {k: stats[k]['metrics'] for k in ('all', 'heldout')},
             'diffs': {k: stats[k]['differences'] for k in ('all', 'heldout')}}, separators=(',', ':')) + ';\n')
with open(os.path.join(R, 'RUNS.md'), 'w') as fh:
    fh.write('# Every detector run in this repository\n\n'
             'Generated by `build_run_browser.py`. For an interactive view with per-contract labels, predictions and the '
             "detector's reasons, open [`docs/index.html`](../../docs/index.html) in a browser.\n\n"
             'Scores are against the DIVE labels; F1 is computed over contracts × 8 DASP categories. '
             'Tokens are per contract, cost is the total of the run at list prices.\n\n'
             '| Group | Run | Contracts | Input | Micro F1 | Macro F1 | Agreement | Tokens | Cost | File |\n'
             '|---|---|---|---|---|---|---|---|---|---|\n' + '\n'.join(md) + '\n')
print(len(manifest), 'runs written')
