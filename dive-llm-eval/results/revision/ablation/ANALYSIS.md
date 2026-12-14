# Step 4 (AnchorSlice r2) vs step 2 (comments + libraries) — 2026-12-14

Setup: same 200 DIVE contracts, same decision rules (`calibrated5`), claude-opus-5, one run per
input. Step 4 uses the frozen `slice_r2`, which is slice_r1 plus corpus cues for arithmetic,
unchecked return values, DoS and front running (see `../calibration/FROZEN.md`).
The 130 held-out contracts were never used in calibration.
Numbers: `step4_vs_step2.json`; script: `revision_step4_analysis.py`.

## Detection
| | Micro F1 (200) | Macro F1 (200) | Micro F1 (130 held-out) | Macro F1 (130) |
|---|---|---|---|---|
| Complete source + rules | 0.695 | 0.575 | 0.681 | 0.558 |
| Old AnchorSlice (submitted) | 0.693 | 0.572 | 0.689 | 0.553 |
| Step 2: comments + libraries | 0.711 | 0.594 | 0.696 | 0.577 |
| **Step 4: AnchorSlice r2** | **0.756** | **0.609** | **0.740** | **0.593** |

Step 4 minus step 2, paired contract-level bootstrap (10,000 resamples):
- Micro F1, 200 contracts: +0.045, 95% CI [+0.024, +0.068]; sign-flip permutation p < 0.001.
- Micro F1, 130 held-out: +0.044, 95% CI [+0.017, +0.074]; permutation p = 0.003.
- Macro F1: +0.015 (200) and +0.016 (130); both CIs include 0, so not significant.
- Against the complete source: +0.060 micro, 95% CI [+0.039, +0.083].

## Per category (200 contracts; FP / FN counts)
| Category | Step 4 F1 | Step 2 F1 | Note |
|---|---|---|---|
| Arithmetic | **0.734** (42/11) | 0.588 (53/27) | Main gain: FN 27 to 11, FP 53 to 42 |
| Time manipulation | **0.672** (37/2) | 0.599 (54/1) | Fewer FP; not cued, so the cause is unclear |
| Access Control | 0.849 (47/3) | 0.835 (43/10) | |
| Reentrancy | 0.810 | 0.815 | Level |
| Unchecked Return Values | 0.783 (4/11) | 0.833 (4/8) | Slightly worse: 3 more FN |
| DoS | 0.462 (14/14) | 0.500 (10/14) | Slightly worse: 4 more FP |
| Bad Randomness | 0.560 | 0.583 | Level |
| Front Running | 0.000 (0/15) | 0.000 (15/15) | Cue removed all 15 false alarms, still finds none |

## Cost per contract
| | Tokens | USD | Seconds |
|---|---|---|---|
| Complete source | 12,351 | 0.088 | 26.8 |
| Step 2 | 10,854 | 0.074 | 19.5 |
| Step 4 | 10,908 | 0.077 | 18.5 |

Step 4 costs about the same as step 2 (+0.5% tokens, +4.6% USD).

## Limits and the control still needed
1. **Cue vs slice.** The gain could come from the corpus cues alone. Running step 2 with the same
   cue lines (about 200 calls) would show whether slicing plus cues beats cues on the complete
   cleaned code. Without it, the safe claim is "AnchorSlice's cued tags improve accuracy over
   cleanup at equal cost", not "slicing improves accuracy".
2. **Single run.** Bootstrap CIs cover contract sampling, not run-to-run variation. Repeated runs
   of steps 2 and 4 would close this.
3. **Cues are learned from DIVE labels**, on contracts disjoint from every evaluation set. The paper
   must say so: they carry how the reference uses each category. On another corpus they would
   need re-estimation.

## Decision 2026-12-14 (user)
The corpus cues are a component of AnchorSlice's architecture, not an add-on to step 2. The
reviewers' question (does cleanup alone give the result?) is answered by step 4 vs step 2. The
step-2-plus-cues control is NOT run. The paper must describe the cue component in the method
section and disclose that its trees are fitted on DIVE labels from contracts disjoint from all
evaluation sets.
