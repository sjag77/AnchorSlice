# AnchorSlice tag calibration — plan agreed with the user on 2026-12-13

Goal: improve AnchorSlice's block tags (and, if needed, its kept lines) so that, under the fixed
decision rules (`--prompt calibrated5`, model `claude-opus-5`), detection F1 beats ablation step 2
(comments removed + verified library collapse, `abl2_libraries`). Step 2 already beats the complete
source: micro F1 0.711 vs 0.695, macro 0.594 vs 0.575, at 10,854 tokens per contract vs 12,351.
The token-efficiency claim against step 2 has been dropped; the new claim is
"structured slice with precise cues improves detection".

## Paper framing decided by the user (2026-12-13)
Token efficiency comes from removing comments and libraries (step 2), not from slicing. AnchorSlice's
reason to exist in the paper is ACCURACY: the category tags on each block must give a clear F1 gain
over step 2. So calibration optimises the tags (precision of when a tag fires, the cue it gives),
and the kept context in the weak categories, for F1 against step 2, not for size. Step 3 (slice
without tags) is then the direct test that the gain comes from the tags. If the gain does not
materialise on the 200, report that honestly.

## Budget update from the user (2026-12-13, overrides the round/set sizes below)
Tokens are scarce. Be efficient and focused:
- Tuning set: about 8 contracts, chosen to be positive or tricky in the weak categories
  (arithmetic and unchecked return values first; DoS / front running only if cheap).
- Check set: about 8 of the worst development contracts in those same categories.
- 1 to 2 rounds, not 4. As soon as the candidate clearly helps on the weak categories without
  hurting the others, freeze it and run step 4 on all 200.
- Fix the weak categories; do not touch what already works.

## Data split (do not break it)
- **Tuning set** — 15 DIVE contracts outside the 200 (`results/exp200/samples_200.json`) AND outside
  DIVE-2000 (`results/revision/sample2000_ids.txt`). Sizes 1,200–30,000 bytes. Enriched so that every
  category has at least 2 positive contracts, plus a few clean ones (it is not reported as an
  evaluation, so prevalence matching does not apply). Labels: `data/Labels/DIVE_Labels.csv`;
  sample format: `prepare_samples.py --ids-file`. Look at errors here and change the slicer here.
- **Check set** — the 15 worst contracts of the 70 DEVELOPMENT contracts (200 minus
  `results/exp200/selected_ids_130.txt`), ranked by wrong cells summed over the complete source
  (`final200/armB_full_cal5.json`), old AnchorSlice (`final200/arm2_v5_slice2.json`) and step 2.
  Only check, never inspect for designing rules. Always run step 2 and the candidate side by side in
  the same round and judge the GAP (regression to the mean: worst contracts improve on rerun anyway).
- **The 130 held-out contracts are not touched.** No result on them until the slicer is frozen.

## Where the old AnchorSlice run loses to step 2 (200 contracts, same rules)
Micro F1 0.693 vs 0.711 (diff -0.017, 95% CI -0.037 to 0.002); macro 0.572 vs 0.594.
Per-category F1 (AnchorSlice / step 2): Arithmetic 0.517 / 0.588 (FN 38 vs 27),
Unchecked Return Values 0.735 / 0.833 (FN 13 vs 8), DoS 0.468 / 0.500; Front Running 0 for both
(15 FP, 15 FN). Reentrancy, Access Control, Bad Randomness, Time are about level.
Priority for the tuning rounds: arithmetic and unchecked return values (the slice hides context the
model needs), then DoS and front running. Use category-level information only; never inspect
individual test contracts.

## Rounds
0. Baseline: `abl2_libraries` and `slice_r1` on tuning + check (60 calls).
1. Error analysis on the tuning set only: per category FN/FP, which tags the relevant blocks carried,
   what the model's reasoning said. Write it to `calibration/round_N.md`.
2. New slicer `slice_r2.py` (copy of slice_r1; `slice_r1` stays frozen). Only GENERAL rules
   (a real vulnerability pattern, never a contract-specific hack). Ideas: more selective tags
   (reentrancy only when an external call precedes a state write; arithmetic only for pre-0.8 or
   unchecked{}), a short reason with each tag, dropping tags that fire on >90% of negatives,
   recovering the 13 view-gate and 12 getter misses. Keep line retention: rerun
   `revision_step2_retention.py`-style check so no labelled line is lost compared with slice_r1.
3. Run `slice_r2` (and step 2 again on the check set) — 30 calls per round. Up to 4 rounds.
4. Freeze the best version by tuning-set F1 gap over step 2, confirmed on the check set.
   The user approved (2026-12-13) running step 4 without asking again once the slicer is ready:
   freeze it, write `calibration/FROZEN.md` (what changed and why, tuning/check results), then
   run step 4 on all 200 through the queue with the frozen slicer (set `step4_anchorslice` to the
   frozen module in `revision_run_queue.py`; output name stays step4_anchorslice). Afterwards
   compare with step 2 (micro/macro F1, per category, held-out 130, paired bootstrap, tokens,
   cost, time) and report in simple Persian. Steps 3 and 1 come after, using the same frozen slicer
   for step 3.

## Limits
Pro plan, 5-hour window. Check `get_usage` before each round; if above ~85%, pause and resume
after the reset. run_eval exits 75 at the limit; rerun with `--resume`.

## Running unattended (user away, 2026-12-13)
The user is away; carry the whole process alone, fully automated.

Record keeping, so all data survive:
- `calibration/STATUS.md`: always current. Phase, what is done, what is next, numbers so far.
  Read it first on every wake-up; update it after every action.
- `calibration/round_N/`: sample files (ids and samples json), every run_eval output and log,
  a frozen copy of the slicer used (`slice_r2_roundN.py`), three rendered example inputs, and the
  analysis (`analysis.md`) with per-category confusion counts for each arm.
- Never overwrite or delete earlier results. New run means a new file name.

Full sequence:
1. Calibration as above.
2. Freeze, then step 4 on all 200 through the queue.
3. Compare step 4 with step 2.
4. Step 3 (frozen slice without tags) and step 1 (comments only) through the queue.
5. Final analysis in `results/revision/ablation/ANALYSIS.md`:
   - micro and macro F1, per category, held-out 130;
   - paired cluster bootstrap and permutation test for step 4 minus step 2, and for step 4 minus step 3 (the tag effect);
   - tokens, cost and time.
   Write a short Persian summary for the user.
The aim is a decisive answer for the reviewers that the tags improve accuracy over cleanup alone,
reached by real improvement only: no tuning on the 130 held-out, and no hiding of an unfavourable
result.
Wake-ups: an hourly recurring job resumes from STATUS.md. If a queue is running or the limit is
hit, just check, update STATUS.md and end the turn quickly.

## Update 2026-12-13 21:00 (user)
Steps 3 and 1 are DROPPED. Only step 4 matters: full focus on step 4 beating step 2. The queue now
runs only step4_anchorslice with module `slice_r2` (must exist and be frozen before the queue starts).
Tuning and check sets are already built in `round_0/` (revision_calib_sets.py): tune = 8 outside
contracts (Arith x3, URV x3, DoS, FR, many with co-labels), check = 8 worst development contracts
in the weak categories (none from the 130).
