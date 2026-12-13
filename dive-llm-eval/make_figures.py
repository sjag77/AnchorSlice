#!/usr/bin/env python3
"""Draw the manuscript figures from the 200-contract results.

    python3 make_figures.py            # -> ../manuscript/fig{1,2,3}*.png (and the conference copy)

Fig. 1  the two arms of the experiment, with what each stage keeps
Fig. 2  per-category F1, ordinary practice against the pipeline
Fig. 3  resource use per contract
"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = [os.path.join(HERE, '..', 'manuscript')]

INK, MUTE, RULE = '#1b2733', '#5a6672', '#c8d0d6'
SLICE, BASE, WARM = '#1f6f8b', '#9fb3bf', '#c2683a'
plt.rcParams.update({'font.family': 'serif',
                     'font.serif': ['Times New Roman', 'DejaVu Serif'],
                     'text.color': INK, 'axes.labelcolor': INK,
                     'xtick.color': MUTE, 'ytick.color': MUTE, 'axes.edgecolor': RULE})

def save(fig, name):
    for d in OUT:
        if os.path.isdir(d):
            fig.savefig(os.path.join(d, name), dpi=400, bbox_inches='tight',
                        facecolor='white', pad_inches=0.08)
    plt.close(fig)
    print('wrote', name)


# ------------------------------------------------------------------ uncertainty
import json as _json
import numpy as _np
_FINAL = os.path.join(HERE, 'results', 'exp200', 'final200')
_ARMS = {'A': 'arm1_simple_full.json', 'B': 'armB_full_cal5.json', 'C': 'arm2_v5_slice2.json'}
_STATS = os.path.join(HERE, 'results', 'revision', 'statistics.json')

def _per_contract(field):
    out = {}
    for a, f in _ARMS.items():
        recs = _json.load(open(os.path.join(_FINAL, f)))['records']
        if field == 'tokens':
            out[a] = _np.array([r['usage']['total_tokens'] for r in recs], float)
        elif field == 'cost':
            out[a] = _np.array([r['cost_usd'] for r in recs], float)
        else:
            out[a] = _np.array([r['wall_seconds'] for r in recs], float)
    return out

def _mean_ci(x, B=10000, seed=0):
    rng = _np.random.default_rng(seed)
    m = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
    return x.mean(), _np.percentile(m, 2.5), _np.percentile(m, 97.5)

# ------------------------------------------------------------------ Fig. 1
def box(ax, x, y, w, h, text, face='white', edge=INK, lw=1.1, fs=9.5, weight='normal'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.008,rounding_size=0.012',
                                linewidth=lw, edgecolor=edge, facecolor=face, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs,
            color=INK, zorder=3, linespacing=1.35, fontweight=weight)

def arrow(ax, x1, y, x2, color=MUTE, lw=1.1):
    ax.add_patch(FancyArrowPatch((x1, y), (x2, y), arrowstyle='-|>', mutation_scale=9,
                                 linewidth=lw, color=color, zorder=1,
                                 shrinkA=0, shrinkB=0))

def figure_pipeline():
    """Architecture: conventional use above, AnchorSlice below."""
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')

    def node(x, y, w, h, text, accent=False, fs=9.2):
        ax.add_patch(FancyBboxPatch((x, y), w, h,
                                    boxstyle='round,pad=0.005,rounding_size=0.010',
                                    linewidth=1.0, edgecolor=SLICE if accent else INK,
                                    facecolor='white' if accent else '#f5f7f8', zorder=3))
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs,
                color=INK, zorder=4, linespacing=1.3)

    def link(x1, y1, x2, y2=None, color=MUTE):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y1 if y2 is None else y2),
                                     arrowstyle='-|>', mutation_scale=8, linewidth=1.0,
                                     color=color, zorder=2, shrinkA=0, shrinkB=0))

    # ---------------- conventional use
    ax.text(0.02, 0.935, 'C O N V E N T I O N A L   U S E', fontsize=8.0, color=MUTE,
            fontweight='bold')
    node(0.02, 0.72, 0.17, 0.16, 'Solidity\ncontract')
    link(0.19, 0.80, 0.575)
    ax.text(0.38, 0.825, 'complete source', fontsize=8.6, style='italic', color=MUTE, ha='center')
    node(0.58, 0.72, 0.16, 0.16, 'LLM detector')
    link(0.74, 0.80, 0.775)
    node(0.78, 0.72, 0.19, 0.16, 'eight DASP\nlabels')
    ax.text(0.97, 0.672, '10,465 tokens  ·  $0.089  ·  20.7 s  ·  F1 0.342',
            fontsize=8.4, color=MUTE, ha='right')

    ax.plot([0.02, 0.97], [0.615, 0.615], color=RULE, lw=0.8, ls=(0, (5, 4)))

    # ---------------- AnchorSlice
    ax.text(0.02, 0.555, 'A N C H O R S L I C E', fontsize=8.0, color=SLICE, fontweight='bold')
    ax.add_patch(FancyBboxPatch((0.205, 0.085), 0.44, 0.415,
                                boxstyle='round,pad=0.006,rounding_size=0.012',
                                linewidth=1.0, edgecolor=SLICE, facecolor='#f3f8fa',
                                linestyle=(0, (4, 3)), zorder=1))
    ax.text(0.215, 0.455, 'static, model-free', fontsize=8.2, color=SLICE, style='italic', zorder=4)

    node(0.02, 0.26, 0.17, 0.14, 'Solidity\ncontract')
    node(0.225, 0.26, 0.125, 0.14, 'anchor set\nDASP 1–8', accent=True, fs=8.8)
    link(0.19, 0.33, 0.222, color=SLICE)

    node(0.375, 0.315, 0.245, 0.135, 'slicer\nstrip · collapse · anchor', accent=True, fs=8.6)
    node(0.375, 0.115, 0.245, 0.135, 'decision rules\nexample · rule · base rate', accent=True, fs=8.6)
    link(0.351, 0.355, 0.372, 0.383, SLICE)
    link(0.351, 0.305, 0.372, 0.183, SLICE)

    link(0.622, 0.383, 0.714, 0.355, SLICE)
    link(0.622, 0.183, 0.714, 0.305, SLICE)
    node(0.72, 0.26, 0.15, 0.14, 'LLM detector')
    link(0.872, 0.33, 0.888)
    node(0.89, 0.26, 0.08, 0.14, 'eight\nlabels')
    ax.text(0.97, 0.212, '11,097 tokens  ·  $0.078', fontsize=8.4, color=SLICE,
            ha='right', fontweight='bold')
    ax.text(0.97, 0.155, '20.3 s  ·  F1 0.693', fontsize=8.4, color=SLICE,
            ha='right', fontweight='bold')

    ax.text(0.02, 0.03,
            'The slicer sets how much the detector reads; the decision rules set how it judges what it reads.',
            fontsize=8.4, color=MUTE, ha='left', style='italic')
    save(fig, 'fig1_pipeline.png')

# ------------------------------------------------------------------ Fig. 2
CATS = ['Reentrancy', 'Access Control', 'Unchecked Return\nValues', 'DoS',
        'Bad Randomness', 'Arithmetic', 'Time manipulation', 'Front Running']
F1_A = [0.19, 0.41, 0.46, 0.17, 0.58, 0.44, 0.67, 0.09]
F1_B = [0.82, 0.82, 0.80, 0.42, 0.58, 0.57, 0.60, 0.00]
F1_C = [0.82, 0.83, 0.74, 0.47, 0.62, 0.52, 0.58, 0.00]
POS = [98, 144, 38, 26, 16, 84, 42, 15]
CATS_KEY = {'Reentrancy': 'Reentrancy', 'Access Control': 'Access Control',
            'Unchecked Return\nValues': 'Unchecked Return Values', 'DoS': 'DoS',
            'Bad Randomness': 'Bad Randomness', 'Arithmetic': 'Arithmetic',
            'Time manipulation': 'Time manipulation', 'Front Running': 'Front Running'}
BASE2 = '#c9d6de'

def figure_per_category():
    order = sorted(range(len(CATS)), key=lambda i: F1_C[i] - F1_A[i], reverse=True)
    cats = [CATS[i] for i in order]
    a_, b_, c_ = [F1_A[i] for i in order], [F1_B[i] for i in order], [F1_C[i] for i in order]
    pos = [POS[i] for i in order]

    fig, ax = plt.subplots(figsize=(7.4, 3.8))
    h = 0.26

    def label(v, y, bar_colour):
        """Value inside the bar when it is long enough, outside when it is not."""
        if False:
            ax.text(v - 0.014, y, f'{v:.2f}', va='center', ha='right', fontsize=7.6,
                    color=INK if bar_colour == BASE2 else 'white', zorder=4)
        else:
            ax.text(v + 0.012, y, f'{v:.2f}', va='center', ha='left', fontsize=7.6,
                    color=bar_colour if bar_colour != BASE2 else MUTE, zorder=4)

    pc = _json.load(open(_STATS))['all']['per_category']
    names = [CATS_KEY[CATS[i]] for i in order]
    for i, (a, b, c) in enumerate(zip(a_, b_, c_)):
        for v, y, col, arm in ((a, i + h, BASE2, 'A'), (b, i, BASE, 'B'), (c, i - h, SLICE, 'C')):
            lo, hi = pc[arm][names[i]]['f1'][1], pc[arm][names[i]]['f1'][2]
            ax.barh(y, v, height=h, color=col, edgecolor='none', zorder=2)
            ax.errorbar([v], [y], xerr=[[max(v - lo, 0)], [max(hi - v, 0)]], fmt='none',
                        ecolor=INK, elinewidth=0.6, capsize=1.6, zorder=3)
        label(a, i + h, BASE2); label(b, i, BASE); label(c, i - h, SLICE)
    ax.set_yticks(range(len(cats)))
    ax.set_yticklabels([f'{c}\n({p} positives)' for c, p in zip(cats, pos)], fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.0); ax.set_xlabel('F1-score against the DIVE labels', fontsize=9.5)
    ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.xaxis.grid(True, color=RULE, lw=0.6, zorder=0); ax.set_axisbelow(True)
    for side in ('top', 'right', 'left'):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.bar(0, 0, color=BASE2, label='A \u00b7 complete source, one-line instruction')
    ax.bar(0, 0, color=BASE, label='B \u00b7 complete source, decision rules')
    ax.bar(0, 0, color=SLICE, label='C \u00b7 AnchorSlice')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.14), fontsize=8.6,
              frameon=False, ncol=3, columnspacing=1.6, handlelength=1.4)
    save(fig, 'fig2_per_category.png')

# ------------------------------------------------------------------ Fig. 3
def figure_resources():
    fig, axes = plt.subplots(1, 4, figsize=(7.4, 2.3))
    tok, cost, sec = _per_contract('tokens'), _per_contract('cost'), _per_contract('seconds')
    m = _json.load(open(_STATS))['all']['metrics']
    panels = [('Tokens per contract', {a: _mean_ci(tok[a]) for a in 'ABC'}, '{:,.0f}', '\u221210.1% vs B'),
              ('Cost per contract (USD)', {a: _mean_ci(cost[a]) for a in 'ABC'}, '{:.3f}', '\u221211.4% vs B'),
              ('Seconds per contract', {a: _mean_ci(sec[a]) for a in 'ABC'}, '{:.1f}', '\u221224.2% vs B'),
              ('F1-score', {a: tuple(m[a]['micro_f1']) for a in 'ABC'}, '{:.3f}', 'B \u2248 C (equivalent)')]
    for ax, (title, vals, fmt, delta) in zip(axes, panels):
        top = max(v[2] for v in vals.values())
        for x, (a, col) in enumerate(zip('ABC', (BASE2, BASE, SLICE))):
            v, lo, hi = vals[a]
            ax.bar([x], [v], width=0.62, color=col, zorder=2)
            ax.errorbar([x], [v], yerr=[[v - lo], [hi - v]], fmt='none', ecolor=INK,
                        elinewidth=0.7, capsize=2.2, zorder=3)
            ax.text(x, hi + top * 0.03, fmt.format(v), ha='center', va='bottom', fontsize=7.6,
                    color=INK, fontweight='bold' if x == 2 else 'normal')
        ax.set_title(title, fontsize=9, pad=14)
        ax.text(0.5, 1.02, delta, transform=ax.transAxes, ha='center', va='bottom',
                fontsize=8.4, color=SLICE, fontweight='bold')
        ax.set_xticks([0, 1, 2]); ax.set_xticklabels(['A', 'B', 'C'], fontsize=9)
        ax.set_ylim(0, top * 1.32); ax.set_yticks([])
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.tick_params(axis='x', length=0)
    fig.subplots_adjust(wspace=0.32)
    save(fig, 'fig3_resources.png')

if __name__ == '__main__':
    figure_pipeline(); figure_per_category(); figure_resources()
