"""Ablation step 2: comment removal plus verified library collapse.

Everything of step 1, except that library units identical to an OpenZeppelin release
(and interfaces of standard names) become one-line stubs, exactly as in AnchorSlice.
No anchoring, no blocks, no tags.

    python3 run_eval.py ... --prompt calibrated5 --slice --slicer abl2_libraries
"""
import slice_r1 as S

PREAMBLE = ("Comments have been removed from this contract, and standard library units that "
            "are identical to a released OpenZeppelin implementation (SafeMath, Ownable, ERC20, "
            "common interfaces, ...) have been replaced by a one-line stub. All other code is "
            "complete and unchanged.")


def render(src, contract_id=''):
    r = S.slice_source(src)
    L = r['lines']
    starts = {a: n for a, _b, n, isb in r['spans'] if isb}
    out = []
    for k, line in enumerate(L):
        if k in starts:
            out.append(f'// [standard {starts[k]} omitted - unmodified reference implementation]')
            continue
        if k in r['collapsed'] or not line.strip():
            continue
        out.append(line.rstrip())
    return '\n'.join(out)
