#!/usr/bin/env python3
"""Manuscript figures for the resubmission (four arms; AnchorSlice with corpus cues).

    python3 make_figures_r2.py     # -> ../manuscript/fig{1,2,3}*.png

Arms: A complete source + one-line instruction; B complete source + decision rules;
Cleanup = comments removed + verified library collapse + decision rules (ablation step 2);
AnchorSlice = full slice with category tags and corpus cues + decision rules (step 4).
Statistics from results/revision/ablation/statistics_4arms.json.
"""
import os, json
import numpy as np
import make_figures as M
from make_figures import plt, FancyBboxPatch, FancyArrowPatch, INK, MUTE, RULE, SLICE, BASE, save

H = M.HERE
FILES = {'A': 'results/exp200/final200/arm1_simple_full.json', 'B': 'results/exp200/final200/armB_full_cal5.json',
         'S2': 'results/revision/ablation/step2_libraries.json', 'S4': 'results/revision/ablation/step4_anchorslice.json'}
ST = json.load(open(os.path.join(H, 'results/revision/ablation/statistics_4arms.json')))
ARMS = ['A', 'B', 'S2', 'S4']
COL = {'A': '#dde5ea', 'B': '#c9d6de', 'S2': BASE, 'S4': SLICE}
LAB = {'A': 'A · complete source, one-line instruction', 'B': 'B · complete source, decision rules',
       'S2': 'Cleanup · comments and libraries removed, rules', 'S4': 'AnchorSlice'}
SHORT = {'A': 'A', 'B': 'B', 'S2': 'Clean-\nup', 'S4': 'Anchor-\nSlice'}


def per_contract(arm, field):
    recs = json.load(open(os.path.join(H, FILES[arm])))['records']
    f = {'tokens': lambda r: r['usage']['total_tokens'], 'cost': lambda r: r['cost_usd'],
         'seconds': lambda r: r['wall_seconds']}[field]
    return np.array([f(r) for r in recs if 'prediction' in r], float)


def figure_pipeline():
    fig, ax = plt.subplots(figsize=(7.4, 3.0))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')

    def node(x, y, w, h, text, accent=False, fs=9.2):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.005,rounding_size=0.010',
                                    linewidth=1.0, edgecolor=SLICE if accent else INK,
                                    facecolor='white' if accent else '#f5f7f8', zorder=3))
        ax.text(x + w / 2, y + h / 2, text, ha='center', va='center', fontsize=fs, color=INK,
                zorder=4, linespacing=1.3)

    def link(x1, y1, x2, y2=None, color=MUTE):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y1 if y2 is None else y2), arrowstyle='-|>',
                                     mutation_scale=8, linewidth=1.0, color=color, zorder=2,
                                     shrinkA=0, shrinkB=0))
    ax.text(0.02, 0.935, 'C O N V E N T I O N A L   U S E', fontsize=8.0, color=MUTE, fontweight='bold')
    node(0.02, 0.72, 0.17, 0.16, 'Solidity\ncontract')
    link(0.19, 0.80, 0.575)
    ax.text(0.38, 0.825, 'complete source', fontsize=8.6, style='italic', color=MUTE, ha='center')
    node(0.58, 0.72, 0.16, 0.16, 'LLM detector')
    link(0.74, 0.80, 0.775)
    node(0.78, 0.72, 0.19, 0.16, 'eight DASP\nlabels')
    ax.text(0.97, 0.672, '10,465 tokens  ·  $0.089  ·  20.7 s  ·  F1 0.342', fontsize=8.4,
            color=MUTE, ha='right')
    ax.plot([0.02, 0.97], [0.615, 0.615], color=RULE, lw=0.8, ls=(0, (5, 4)))
    ax.text(0.02, 0.555, 'A N C H O R S L I C E', fontsize=8.0, color=SLICE, fontweight='bold')
    ax.add_patch(FancyBboxPatch((0.205, 0.085), 0.44, 0.415, boxstyle='round,pad=0.006,rounding_size=0.012',
                                linewidth=1.0, edgecolor=SLICE, facecolor='#f3f8fa', linestyle=(0, (4, 3)), zorder=1))
    ax.text(0.215, 0.455, 'static, model-free', fontsize=8.2, color=SLICE, style='italic', zorder=4)
    node(0.02, 0.26, 0.17, 0.14, 'Solidity\ncontract')
    node(0.225, 0.26, 0.125, 0.14, 'anchor set\nDASP 1–8', accent=True, fs=8.8)
    link(0.19, 0.33, 0.222, color=SLICE)
    node(0.375, 0.315, 0.245, 0.135, 'slicer\nstrip · collapse · anchor · cue', accent=True, fs=8.4)
    node(0.375, 0.115, 0.245, 0.135, 'decision rules\nexample · rule · base rate', accent=True, fs=8.6)
    link(0.351, 0.355, 0.372, 0.383, SLICE); link(0.351, 0.305, 0.372, 0.183, SLICE)
    link(0.622, 0.383, 0.714, 0.355, SLICE); link(0.622, 0.183, 0.714, 0.305, SLICE)
    node(0.72, 0.26, 0.15, 0.14, 'LLM detector')
    link(0.872, 0.33, 0.888)
    node(0.89, 0.26, 0.08, 0.14, 'eight\nlabels')
    ax.text(0.97, 0.212, '10,908 tokens  ·  $0.077', fontsize=8.4, color=SLICE, ha='right', fontweight='bold')
    ax.text(0.97, 0.155, '18.5 s  ·  F1 0.756', fontsize=8.4, color=SLICE, ha='right', fontweight='bold')
    ax.text(0.02, 0.03, 'Stripping and collapse set how much the detector reads; anchors, cues and rules set how it judges it.',
            fontsize=8.4, color=MUTE, ha='left', style='italic')
    save(fig, 'fig1_pipeline.png')


CATS = ['Reentrancy', 'Access Control', 'Unchecked Return Values', 'DoS', 'Bad Randomness',
        'Arithmetic', 'Time manipulation', 'Front Running']
POS = {'Reentrancy': 98, 'Access Control': 144, 'Arithmetic': 84, 'Unchecked Return Values': 38, 'DoS': 26,
       'Bad Randomness': 16, 'Front Running': 15, 'Time manipulation': 42}


def figure_per_category():
    pc = ST['all']['per_category']
    f1 = {a: {c: pc[a][c]['f1'] for c in CATS} for a in ARMS}
    order = sorted(CATS, key=lambda c: f1['S4'][c][0] - f1['S2'][c][0], reverse=True)
    fig, ax = plt.subplots(figsize=(7.4, 4.6)); h = 0.2
    for i, c in enumerate(order):
        for k, a in enumerate(ARMS):
            v, lo, hi = f1[a][c]; y = i + (1.5 - k) * h
            ax.barh(y, v, height=h, color=COL[a], edgecolor='none', zorder=2)
            ax.errorbar([v], [y], xerr=[[max(v - lo, 0)], [max(hi - v, 0)]], fmt='none', ecolor=INK,
                        elinewidth=0.55, capsize=1.4, zorder=3)
            ax.text(min(hi, 1) + 0.012, y, f'{v:.2f}', va='center', ha='left', fontsize=6.9,
                    color=SLICE if a == 'S4' else MUTE, fontweight='bold' if a == 'S4' else 'normal', zorder=4)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([f'{c}\n({POS[c]} positives)' for c in order], fontsize=8.8)
    ax.invert_yaxis(); ax.set_xlim(0, 1.08); ax.set_xticks([0, .2, .4, .6, .8, 1])
    ax.set_xlabel('F1-score against the DIVE labels', fontsize=9.5)
    ax.xaxis.grid(True, color=RULE, lw=0.6, zorder=0); ax.set_axisbelow(True)
    for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    for a in ARMS: ax.bar(0, 0, color=COL[a], label=LAB[a])
    ax.legend(loc='upper center', bbox_to_anchor=(0.45, -0.11), fontsize=8.2, frameon=False, ncol=2,
              columnspacing=1.4, handlelength=1.4)
    save(fig, 'fig2_per_category.png')


def figure_resources():
    fig, axes = plt.subplots(1, 4, figsize=(7.4, 2.5))
    m = ST['all']['metrics']
    tok = {a: M._mean_ci(per_contract(a, 'tokens')) for a in ARMS}
    cost = {a: M._mean_ci(per_contract(a, 'cost')) for a in ARMS}
    sec = {a: M._mean_ci(per_contract(a, 'seconds')) for a in ARMS}
    f1 = {a: tuple(m[a]['micro_f1']) for a in ARMS}
    panels = [('Tokens per contract', tok, '{:,.0f}', '−11.7% vs B'),
              ('Cost per contract (USD)', cost, '{:.3f}', '−11.7% vs B'),
              ('Seconds per contract', sec, '{:.1f}', '−31.1% vs B'),
              ('Micro F1-score', f1, '{:.3f}', '+0.045 vs Cleanup')]
    for ax, (title, vals, fmt, delta) in zip(axes, panels):
        top = max(v[2] for v in vals.values())
        for x, a in enumerate(ARMS):
            v, lo, hi = vals[a]
            ax.bar([x], [v], width=0.66, color=COL[a], zorder=2)
            ax.errorbar([x], [v], yerr=[[v - lo], [hi - v]], fmt='none', ecolor=INK, elinewidth=0.7,
                        capsize=2.0, zorder=3)
            ax.text(x, hi + top * 0.03, fmt.format(v), ha='center', va='bottom', fontsize=6.4, rotation=90,
                    color=INK, fontweight='bold' if a == 'S4' else 'normal')
        ax.set_title(title, fontsize=8.8, pad=14)
        ax.text(0.5, 1.02, delta, transform=ax.transAxes, ha='center', va='bottom', fontsize=8.0,
                color=SLICE, fontweight='bold')
        ax.set_xticks(range(4)); ax.set_xticklabels([SHORT[a] for a in ARMS], fontsize=6.2)
        ax.set_ylim(0, top * 1.5); ax.set_yticks([])
        for s in ('top', 'right', 'left'): ax.spines[s].set_visible(False)
        ax.tick_params(axis='x', length=0)
    fig.subplots_adjust(wspace=0.3)
    save(fig, 'fig3_resources.png')


if __name__ == '__main__':
    figure_pipeline(); figure_per_category(); figure_resources()
