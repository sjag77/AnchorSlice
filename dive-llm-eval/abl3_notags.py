"""Ablation step 3: the full revised slice without category tags (reviewers 1 and 3).

Identical lines to AnchorSlice (slice_r1) in identical blocks; only the candidate
categories are removed from every block header, and the preamble no longer mentions them.

    python3 run_eval.py ... --prompt calibrated5 --slice --slicer abl3_notags
"""
import re
import slice_r1 as S

PREAMBLE = """This contract has been reduced by a STATIC pre-filter before \
being shown to you. Lines that matched no lexical anchor for any DASP category were \
removed, standard unmodified library code (SafeMath, IERC20, Ownable, ...) was collapsed \
to a stub, and the remainder is grouped into numbered blocks, e.g.
    // --- BLOCK 4 | src L37-60

The filter has no understanding of the code; it only keeps regions that contain tokens \
associated with some vulnerability category. Judge each block on its merits and mark a \
category 1 only when the flaw is genuinely present and reachable.

Omitted code contained no anchor for any category. Do not speculate about it."""

_TAG = re.compile(r'^(// --- BLOCK \d+ \| src L\d+-\d+) \| candidates: .*$', re.M)


def render(src, contract_id=''):
    out = S.render(src, contract_id)
    out = _TAG.sub(r'\1', out)
    return out.replace('// Each block lists the DASP categories whose static anchors fired inside it.\n', '')
