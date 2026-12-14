# Frozen cue component (slice_r2) — 2026-12-14 01:00

Frozen after calibration round 1, before the 200-contract run. Not changed afterwards.

- Module: `dive-llm-eval/slice_r2.py` (copies: `slice_r2_FROZEN.py`, `round_1/slice_r2_round1.py`).
- Trees: `round_1/cue_trees.pkl`, fitted by `revision_calib_cues.py` on 6,188 DIVE contracts
  (1,200–30,000 bytes) disjoint from the 200-contract sample, DIVE-2000 and the 8 tuning contracts.
  Report and pool ids: `round_1/cue_trees_report.json`.
- What changed relative to slice_r1: kept lines, blocks and tags identical; a CORPUS CUES header
  for Arithmetic, Unchecked Return Values, DoS and Front Running (leaf label rate + tree path),
  and a preamble that explains the cues as calibrated prior evidence.
- Why: in round 0 the tuning-set errors were arithmetic false positives on guarded pre-0.8
  tokens; on the disjoint pool DIVE labels arithmetic in 65.7% of 0.8+ contracts without
  SafeMath but 28.8% of pre-0.8 ones (`round_1/arith_by_version.json`), the opposite of the
  textbook rule.
- Calibration results (micro F1): round 0 tune: Cleanup 0.745, slice_r1 0.836; check: 0.591, 0.571.
  Round 1 tune: Cleanup 0.778, slice_r2 0.885; check: 0.558, 0.619.
- The 130 held-out contracts were not used at any point.
