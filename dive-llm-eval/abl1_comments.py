"""Ablation step 1: comment removal only (reviewer 1, comment-removal-only configuration).

The complete contract with comments and blank lines removed. No preamble: the prompt
is identical to Arm B's except that comments are gone.

    python3 run_eval.py ... --prompt calibrated5 --slice --slicer abl1_comments
"""
import slice_r1 as S

PREAMBLE = None


def render(src, contract_id=''):
    lines = S.strip_comments(src).split('\n')
    return '\n'.join(l.rstrip() for l in lines if l.strip())
