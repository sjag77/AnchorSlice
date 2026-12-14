"""AnchorSlice r2: slice_r1 plus corpus cues on the tags of the weak categories.

Same kept lines and blocks as slice_r1. For arithmetic, unchecked return values, DoS and
front running, the header adds the anchor pattern the contract shows and how often the
reference labels contracts with that pattern, estimated by a depth-3 tree on 6,188 DIVE
contracts disjoint from the 200-contract sample, DIVE-2000 and the tuning set
(revision_calib_cues.py; trees in results/revision/calibration/round_1/cue_trees.pkl).
"""
import os, pickle
import numpy as np
import slice_r1 as S
from slice_r1 import slice_source, kept_lines, LBL, strip_comments, functions  # noqa: F401
from revision_calib_cues import features

_H = os.path.dirname(os.path.abspath(__file__))
_T = pickle.load(open(os.path.join(_H, 'results/revision/calibration/round_1/cue_trees.pkl'), 'rb'))
CUED = ['Arithmetic', 'Unchecked Return Values', 'DoS', 'Front Running']
NICE = {'minor_version': 'compiler 0.x minor version', 'safemath': 'uses SafeMath',
        'unchecked_block': 'unchecked{} blocks', 'raw_add_sub': 'raw +/- operations',
        'mul': 'multiplications', 'div': 'divisions', 'time_arith': 'arithmetic on time',
        'low_call': 'low-level .call', 'send': '.send calls', 'transfer_eth': 'ETH .transfer',
        'erc20_transfer': 'token transfer calls', 'checked_call': 'checked call results',
        'delegatecall': 'delegatecall', 'loops': 'loops', 'loop_over_length': 'loops over .length',
        'push': 'array pushes', 'approve': 'approve functions', 'swap': 'swap calls',
        'price_set': 'price assignments', 'payable_fn': 'payable', 'erc20_like': 'ERC20 transferFrom',
        'interface_calls': 'interface calls', 'modifiers': 'modifiers', 'owner': 'owner variable',
        'timestamp': 'now/block.timestamp uses', 'code_lines': 'code lines'}

PREAMBLE = S.__dict__.get('PREAMBLE') or ''
PREAMBLE = """This contract has been reduced by a STATIC pre-filter before being shown to you. \
Lines that matched no lexical anchor for any DASP category were removed, standard unmodified \
library code was collapsed to a stub, and the remainder is grouped into numbered blocks whose \
header lists the candidate categories whose anchors fired inside it.

A CORPUS CUES section precedes the blocks for four categories (Arithmetic, Unchecked Return \
Values, DoS, Front Running). Each cue states the anchor pattern this contract shows and how \
often the reference labels contracts with that pattern as the category, measured on thousands \
of other contracts of the same corpus. Treat a cue as calibrated prior evidence about how the \
reference uses the category: a low rate means contracts like this one are usually NOT labelled \
even when the textbook pattern is present; a high rate means they usually are. Combine it with \
what you see in the blocks; it never replaces reading the code.

Omitted code contained no anchor for any category. Do not speculate about it."""


def _cue(cat, f):
    t = _T['trees'][cat]; names = _T['names']
    x = np.array([[f[n] for n in names]])
    node, path = 0, []
    tr = t.tree_
    while tr.children_left[node] != -1:
        n = names[tr.feature[node]]; th = tr.threshold[node]
        if x[0, tr.feature[node]] <= th:
            path.append(f'{NICE.get(n, n)} <= {th:g}' if th % 1 else f'{NICE.get(n, n)} <= {int(th)}')
            node = tr.children_left[node]
        else:
            path.append(f'{NICE.get(n, n)} > {th:g}')
            node = tr.children_right[node]
    v = tr.value[node][0]; p = v[1] / v.sum() if v.sum() else 0
    return p, path


def render(src, contract_id='', cap=10, pad=2):
    out = S.render(src, contract_id, cap, pad)
    f = features(src)
    cues = ['// --- CORPUS CUES (reference label rate for contracts with this anchor pattern) ---']
    for c in CUED:
        p, path = _cue(c, f)
        cues.append(f'// {c}: {p:.0%} of similar contracts labelled  [{"; ".join(path)}]')
    lines = out.split('\n')
    # place cues right after the contract header comment lines
    i = 0
    while i < len(lines) and lines[i].startswith('//') and not lines[i].startswith('// ---'):
        i += 1
    return '\n'.join(lines[:i] + cues + lines[i:])
