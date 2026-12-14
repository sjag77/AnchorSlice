# Status
- 2026-12-13 20:40: step 2 done (micro 0.711, macro 0.594). Queue held before step 4.
  Calibration not started; begins after the limit resets at 00:00 local.
- Next: build the tuning and check sets (calibration/round_0/), then run the baseline round.
- 2026-12-13 21:00: tuning/check sets built in round_0/ (no model calls). Steps 3 and 1 dropped.
  Queue edited to run only step4 with slice_r2. Next: baseline round (abl2_libraries + slice_r1
  on tune and check, 32 calls) after the limit reset.
- 2026-12-14 00:07: round 0 baseline started (32 calls).
- 2026-12-14 00:45: round 0 done. Tune micro F1: step2 0.745, slice_r1 0.836. Check: step2 0.591, slice_r1 0.571 (n=8, noisy).
  Error analysis on the tuning set: arithmetic false positives on guarded 0.4 tokens. Corpus finding on a disjoint pool:
  DIVE arithmetic rate is 26% for pre-0.8 without SafeMath and 63% for 0.8+ without SafeMath, against the textbook rule.
  Built corpus cue trees (revision_calib_cues.py; cv AUC: Arith 0.75, URV 0.94, DoS 0.81, FR 0.85) and slice_r2 = slice_r1 + cue lines for those 4 categories.
  Round 1 started: abl2 and slice_r2 on tune and check (32 calls).
- 2026-12-14 01:00: round 1 done. slice_r2 beats step 2 on tune (0.885 vs 0.778) and check (0.619 vs 0.558). FROZEN (FROZEN.md).
  Step 4 on all 200 started through the queue (module slice_r2).
- 2026-12-14 01:25: step 4 DONE (0 failures). Micro F1 0.756 vs step 2 0.711 (+0.045, CI 0.024-0.068); held-out 130 +0.044 (CI 0.017-0.074).
  Macro +0.015, not significant. ANALYSIS.md written; hourly job deleted. Suggested next: step 2 + cues control, repeated runs.
- 2026-12-14: user decided the cues are a component of AnchorSlice; no step-2-plus-cues control.
  Manuscript revised (four arms, new Section III-G), highlighted PDF, response letter, run browser
  (docs/index.html) and README updated. FROZEN.md written (it was referenced but missing).
