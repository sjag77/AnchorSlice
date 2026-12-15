#!/usr/bin/env python3
"""Live dashboard for the revision runs: python3 revision_dashboard.py [port] [ablation|repeats]

Serves a page on localhost that refreshes every 5 s from the run checkpoints of
results/revision/ablation/: progress per step, every contract as it completes, and
running micro/macro F1 against the complete source on the same contracts. Read-only.
"""
import json, os, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = sys.argv[2] if len(sys.argv) > 2 else 'ablation'
D = os.path.join(HERE, 'results', 'revision', QUEUE)
F = os.path.join(HERE, 'results', 'exp200', 'final200')
CATS = ['Reentrancy', 'Access Control', 'Arithmetic', 'Unchecked Return Values',
        'DoS', 'Bad Randomness', 'Front Running', 'Time manipulation']
SHORT = ['RE', 'AC', 'AR', 'UR', 'DoS', 'BR', 'FR', 'TM']
STEPS = [('step2_libraries', '2 · comments + libraries'), ('step4_anchorslice', '4 · AnchorSlice (full)'),
         ('step3_notags', '3 · slice without tags'), ('step1_comments', '1 · comments removed')]
B = {r['contractID']: r for r in json.load(open(os.path.join(F, 'armB_full_cal5.json')))['records']}
BLABEL = {}
TITLE = 'Ablation runs'
TOTAL = 200
if QUEUE == 'humanaudited':     # SmartBugs-curated: recall of the human-annotated faults
    TITLE = 'SmartBugs-curated (human-annotated)'
    STEPS = [('smartbugs_anchorslice', 'AnchorSlice · SmartBugs-curated')]
    TOTAL = len(json.load(open(os.path.join(D, 'smartbugs_samples.json')))['samples'])
if QUEUE == 'opensource':       # local open-weight detector against AnchorSlice with Opus
    TITLE = 'AnchorSlice with Qwen2.5-Coder 7B (local)'
    A1 = os.path.join(HERE, 'results', 'revision', 'ablation')
    R1 = {'qwen25coder7b': {r['contractID']: r for r in json.load(open(os.path.join(A1, 'step4_anchorslice.json')))['records'] if 'prediction' in r}}
    STEPS = [('qwen25coder7b_anchorslice_130', 'AnchorSlice · Qwen2.5-Coder 7B on 130 held-out contracts')]
    TOTAL = 130
if QUEUE == 'sonnet':           # AnchorSlice with Sonnet against AnchorSlice with Opus
    TITLE = 'AnchorSlice with Claude Sonnet'
    A1 = os.path.join(HERE, 'results', 'revision', 'ablation')
    R1 = {'sonnet': {r['contractID']: r for r in json.load(open(os.path.join(A1, 'step4_anchorslice.json')))['records'] if 'prediction' in r}}
    STEPS = [('sonnet_anchorslice', 'AnchorSlice · Claude Sonnet')]
if QUEUE == 'repeats':          # each repeat is compared with run 1 of the same arm
    TITLE = 'Repeated runs'
    A1 = os.path.join(HERE, 'results', 'revision', 'ablation')
    R1 = {k: {r['contractID']: r for r in json.load(open(os.path.join(A1, f)))['records'] if 'prediction' in r}
          for k, f in (('cleanup', 'step2_libraries.json'), ('anchorslice', 'step4_anchorslice.json'))}
    STEPS = [('cleanup_run2', 'Cleanup · run 2'), ('anchorslice_run2', 'AnchorSlice · run 2'),
             ('cleanup_run3', 'Cleanup · run 3'), ('anchorslice_run3', 'AnchorSlice · run 3')]


def load(name):
    for p in (os.path.join(D, name + '.json.partial'), os.path.join(D, name + '.json')):
        if os.path.exists(p):
            try:
                return [r for r in json.load(open(p))['records'] if 'prediction' in r]
            except Exception:
                return []
    return []


def scores(recs):
    tp = fp = fn = 0; per = [[0, 0, 0] for _ in CATS]; agree = 0
    for r in recs:
        for j, c in enumerate(CATS):
            g, p = int(r['ground_truth'][c]), int(r['prediction'].get(c, 0))
            agree += g == p
            if g and p: tp += 1; per[j][0] += 1
            elif p: fp += 1; per[j][1] += 1
            elif g: fn += 1; per[j][2] += 1
    n = len(recs)
    micro = 2 * tp / (2 * tp + fp + fn) if n else 0
    macro = sum((2 * a / (2 * a + b + c) if 2 * a + b + c else 0) for a, b, c in per) / 8 if n else 0
    return {'micro': micro, 'macro': macro, 'agree': agree / (8 * n) if n else 0}


def data():
    out = {'steps': [], 'log': ''}
    q = os.path.join(D, 'queue.log')
    if not os.path.exists(q) and STEPS:
        q = os.path.join(D, STEPS[0][0] + '.log')
    if os.path.exists(q):
        out['log'] = ''.join(open(q).readlines()[-6:])
    for name, label in STEPS:
        recs = load(name)
        ids = [r['contractID'] for r in recs]
        mine = scores(recs)
        Bs, blabel = (R1[name.split('_')[0]], 'Opus' if QUEUE in ('sonnet', 'opensource') else 'run 1') if QUEUE in ('repeats', 'sonnet', 'opensource') else ({}, '') if QUEUE == 'humanaudited' else (B, 'complete source')
        base = scores([Bs[i] for i in ids if i in Bs])
        n = len(recs)
        feed = []
        for r in reversed(recs[-25:]):
            cells = []
            for c, s in zip(CATS, SHORT):
                g, p = int(r['ground_truth'][c]), int(r['prediction'].get(c, 0))
                cells.append([s, 'tp' if g and p else 'fp' if p else 'fn' if g else 'tn'])
            feed.append({'id': r['contractID'], 'agree': r['agreement'], 'tok': r['usage']['total_tokens'],
                         'sec': r['wall_seconds'], 'cells': cells})
        g_ = sum(int(r['ground_truth'][c]) for r in recs for c in CATS)
        f_ = sum(int(r['ground_truth'][c]) and int(r['prediction'].get(c, 0)) for r in recs for c in CATS)
        out['steps'].append({'name': label, 'n': n, 'total': TOTAL, 'mine': mine, 'base': base,
                             'recall': f_ / g_ if g_ else 0, 'found': f_, 'annot': g_,
                             'tok': sum(r['usage']['total_tokens'] for r in recs) / n if n else 0,
                             'cost': sum(r['cost_usd'] for r in recs) / n if n else 0,
                             'btok': sum(Bs[i]['usage']['total_tokens'] for i in ids if i in Bs) / n if n else 0,
                             'blabel': blabel,
                             'feed': feed})
    return out


PAGE = r'''<!doctype html><html><head><meta charset="utf-8"><title>__TITLE__</title>
<style>
:root{--bg:#f6f8f9;--card:#fff;--ink:#1b2733;--mute:#5a6672;--line:#dde3e7;--acc:#1f6f8b;--tp:#2e7d4f;--fp:#c2683a;--fn:#b03a3a;--tn:#e4e9ec}
@media (prefers-color-scheme:dark){:root{--bg:#12171b;--card:#1a2127;--ink:#e6edf2;--mute:#9aa7b2;--line:#2b343b;--tn:#2b343b}}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.45 -apple-system,system-ui,sans-serif}
main{max-width:1180px;margin:0 auto;padding:18px 16px}
h1{font-size:18px;margin:0 0 4px} .sub{color:var(--mute);font-size:12.5px;margin-bottom:14px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.card h2{font-size:14px;margin:0 0 8px}
.bar{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin:6px 0 10px}.bar>i{display:block;height:100%;background:var(--acc)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums} td,th{padding:3px 4px;text-align:right} th{color:var(--mute);font-weight:500;font-size:12px} td:first-child,th:first-child{text-align:left}
.up{color:var(--tp)} .down{color:var(--fn)}
.feed{margin-top:10px;max-height:330px;overflow:auto;border-top:1px solid var(--line)}
.row{display:flex;align-items:center;gap:6px;padding:4px 0;border-bottom:1px solid var(--line);font-size:12px}
.id{width:52px;color:var(--mute)} .c{width:30px;text-align:center;border-radius:4px;font-size:10.5px;padding:1px 0;color:#fff}
.tp{background:var(--tp)} .fp{background:var(--fp)} .fn{background:var(--fn)} .tn{background:var(--tn);color:var(--mute)}
.meta{margin-left:auto;color:var(--mute);white-space:nowrap}
pre{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px;font-size:12px;white-space:pre-wrap;margin-top:12px}
.legend span{display:inline-block;margin-right:10px;font-size:12px}.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px}
</style></head><body><main>
<h1>__TITLE__ — live</h1>
<div class="sub">Decision rules fixed. Ablation: each step against the complete source; repeats: each run against run 1 of the same arm, on the same contracts. Refreshes every 5 s.
<span class="legend"><span><i class="tp"></i>found</span><span><i class="fn"></i>missed</span><span><i class="fp"></i>false alarm</span><span><i class="tn"></i>correct no</span></span></div>
<div class="grid" id="g"></div><pre id="log"></pre></main>
<script>
const f=(x,d=3)=>x.toFixed(d);
function delta(a,b){const d=a-b;return `<span class="${d>=0?'up':'down'}">${d>=0?'+':''}${f(d)}</span>`}
async function tick(){
 try{const r=await fetch('/data');const j=await r.json();
 document.getElementById('g').innerHTML=j.steps.map(s=>`<div class="card"><h2>${s.name}</h2>
 <div>${s.n} / ${s.total} contracts</div><div class="bar"><i style="width:${100*s.n/s.total}%"></i></div>
 ${s.blabel===''&&s.n?`<div style="font-size:22px;margin:4px 0">recall of annotated faults <b>${f(s.recall)}</b> <span class="sub">(${s.found} / ${s.annot})</span></div>`:''}
 ${s.n?`<table><tr><th></th><th>this run</th><th>${s.blabel}</th><th>Δ</th></tr>
 <tr><td>micro F1</td><td>${f(s.mine.micro)}</td><td>${f(s.base.micro)}</td><td>${delta(s.mine.micro,s.base.micro)}</td></tr>
 <tr><td>macro F1</td><td>${f(s.mine.macro)}</td><td>${f(s.base.macro)}</td><td>${delta(s.mine.macro,s.base.macro)}</td></tr>
 <tr><td>agreement</td><td>${f(s.mine.agree)}</td><td>${f(s.base.agree)}</td><td>${delta(s.mine.agree,s.base.agree)}</td></tr>
 <tr><td>tokens / contract</td><td>${Math.round(s.tok).toLocaleString()}</td><td>${Math.round(s.btok).toLocaleString()}</td><td></td></tr>
 <tr><td>cost / contract</td><td>$${f(s.cost)}</td><td></td><td></td></tr></table>
 <div class="feed">${s.feed.map(r=>`<div class="row"><span class="id">#${r.id}</span>${r.cells.map(c=>`<span class="c ${c[1]}">${c[0]}</span>`).join('')}<span class="meta">${r.agree}/8 · ${r.tok.toLocaleString()} tok · ${r.sec.toFixed(0)}s</span></div>`).join('')}</div>`:'<div class="sub">waiting</div>'}</div>`).join('');
 document.getElementById('log').textContent=j.log||'';}catch(e){}
}
tick();setInterval(tick,5000);
</script></body></html>'''


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith('/data'):
            body = json.dumps(data()).encode(); ctype = 'application/json'
        else:
            body = PAGE.replace('__TITLE__', TITLE).encode(); ctype = 'text/html; charset=utf-8'
        self.send_response(200); self.send_header('Content-Type', ctype)
        self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    HTTPServer(('127.0.0.1', port), H).serve_forever()
