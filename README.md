# AnchorSlice

**Anchor-guided static slicing for token-efficient and more accurate smart contract vulnerability detection.**

AnchorSlice is a purely lexical pre-processing stage that reduces a Solidity contract to the
fragments that could host each [DASP Top 10](https://dasp.co) vulnerability category *before* the
source reaches a detector. Regular expressions, brace matching and fixed lookup tables decide what
survives, so the stage itself costs no model call:

1. strip comments and blank lines
2. collapse library code, but only when every function is identical to a released OpenZeppelin
   implementation (all 87 releases, v1.0.0–v5.7.0)
3. match per-category anchor regexes line by line
4. expand each hit to its innermost enclosing brace block (capped), merge overlaps, and tag each
   block with the categories whose anchors fired
5. one-hop dependency closure: state variables, callee signatures and applied modifiers
6. **corpus cues**: for arithmetic, unchecked return values, DoS and front running, a header line
   states how often contracts with the same anchor profile carry the label (depth-3 trees over 26
   lexical counts, fitted on 6,188 DIVE contracts disjoint from every evaluation set)

The slicer is shipped with **anchor-derived decision rules**: a short instruction that tells the
detector what each category means in the corpus at hand.

## Headline result

200 DIVE contracts, 1,600 label cells, 463 labelled vulnerabilities, Claude Opus 5, one call per
contract, the same decision rules in every arm except A. 95% contract-level bootstrap intervals.

| | A · complete source, one-line instruction | B · complete source, rules | Cleanup · comments + libraries removed, rules | **AnchorSlice** |
|---|---|---|---|---|
| Micro F1 | 0.342 | 0.695 | 0.711 [0.677, 0.743] | **0.756** [0.723, 0.787] |
| Micro F1, 130 held-out contracts | 0.340 | 0.681 | 0.696 | **0.740** |
| Macro F1 | 0.377 | 0.575 | 0.594 | **0.609** |
| Missed / false alarms | 314 / 259 | 92 / 233 | 85 / 223 | **67 / 189** |
| Tokens per contract | 10,465 | 12,351 | 10,854 | 10,908 |
| Cost per contract | $0.089 | $0.088 | $0.074 | $0.077 |
| Seconds per contract | 20.7 | 26.8 | 19.5 | 18.5 |

- **The decision rules buy most of the accuracy**: A → B raises micro F1 by 0.353 (95% CI 0.311–0.394).
- **Removing comments and verified library code buys the token saving**: −12.1% tokens against B,
  non-inferior in F1 (90% CI of the difference +0.002 to +0.028).
- **The anchored, tagged and cued slice buys accuracy at the same budget**: +0.045 micro F1 over the
  cleanup (95% CI 0.024–0.067, permutation p < 10⁻⁴), +0.044 on the held-out contracts; the largest
  gain is arithmetic (F1 0.59 → 0.73). The slicer of the original submission, with tags but no cues,
  did not improve on the cleanup (0.693).
- **The gain is not run-to-run noise**: three runs each of Cleanup and AnchorSlice vary by at most
  0.008 in micro F1 (Cleanup 0.711 / 0.703 / 0.706, AnchorSlice 0.756 / 0.758 / 0.755); pooled over the
  runs the gain is +0.050 (95% CI 0.033–0.067), and macro F1 rises by +0.025 (0.005–0.045).
- Against the complete source with the same rules, AnchorSlice reads 11.7% fewer tokens, costs 11.7%
  less and takes 31.1% less time while raising micro F1 by 0.060.

- **On human-annotated contracts**: on the 139 SmartBugs-curated contracts with a hand-annotated fault in
  DASP 1–8 (comments removed, since they contain the annotations), AnchorSlice detects 96.4% of the
  annotated faults (95% CI 92.8–99.3%). SmartBugs annotates one fault per contract while AnchorSlice is
  multi-label, so recall is the measure that dataset supports.

- **With a second detector** (Claude Sonnet 5, everything else unchanged): micro F1 0.595, macro F1 0.576,
  precision 0.661, against 0.756 / 0.609 / 0.677 with Opus. Precision transfers; recall is lower (0.540),
  mostly in access control, so the decision rules carry the operating point of the detector they were
  derived with.

- **With an open-weight detector run on a laptop** (Qwen2.5-Coder-7B-Instruct, 4-bit, Ollama, CPU): micro F1
  0.533 on the 130 held-out contracts, above the one-line instruction given to Opus (0.340), at no cost.
  Set up with `setup_local_model.sh` (or `import_local_model.sh` for a downloaded GGUF) and run with
  `run_local_model.sh`; `run_eval.py --backend ollama` uses the same prompt, input and schema.

What the slicer keeps is validated without any detector: all 463 labelled category instances keep a
tagged block (≥ 99.4% per category on 2,000 unseen contracts), 215 of 216 hand-annotated vulnerable
lines of SmartBugs-curated and 93.5% of 866 audited DAppSCAN findings survive.

Scores measure agreement with DIVE's tool-consensus labels, and the decision rules and the corpus cues
both follow that annotation policy; on another corpus they would be re-estimated.

## Browse every run

**[`docs/index.html`](docs/index.html)** shows every detector run in this repository (46 runs, from
the pilot to the paper's four arms and the cue calibration): per-category scores and, for every
contract, the DIVE labels, the detector's labels, its confidence, its stated reasons, tokens and cost.
Open the file in a browser (no server needed) or serve `docs/` with GitHub Pages. A plain table of the
same runs is in [`dive-llm-eval/results/RUNS.md`](dive-llm-eval/results/RUNS.md). Rebuild both with
`python3 build_run_browser.py`.

## Repository layout

```
dive-llm-eval/
├── slice_r2.py                  AnchorSlice as in the paper: slice_r1 + corpus-cue header
├── slice_r1.py                  revised slicer (verified library collapse, dependency closure)
├── slice2_exp200.py             slicer of the original submission, archived unchanged
├── abl1_comments.py, abl2_libraries.py, abl3_notags.py   ablation inputs (abl2 = the Cleanup arm)
├── revision_calib_cues.py       fits the cue trees on 6,188 disjoint DIVE contracts
├── run_eval.py                  query the detector per contract, score against DIVE
├── revision_run_queue.py        unattended queue (pauses at usage limits, resumes)
├── revision_statistics.py       contract-level bootstrap, permutation test, GEE, equivalence
├── revision_step4_analysis.py   AnchorSlice vs Cleanup
├── revision_*_retention.py      statement-level retention on SmartBugs-curated and DAppSCAN
├── revision_program_slicing.py  dependence-based program-slicing baseline (Slither)
├── make_figures_r2.py           figures of the revised paper
├── build_run_browser.py         builds docs/index.html and results/RUNS.md
├── PROMPT.md                    exact CLI call, system prompts and JSON schema
├── data/                        DIVE labels, tool results, contract sources per round
└── results/
    ├── RUNS.md                  catalogue of every run
    ├── exp200/                  Arms A and B and the original slicer on the 200 contracts
    ├── revision/ablation/       Cleanup and AnchorSlice on the 200 contracts, statistics, analysis
    ├── revision/repeats/        runs 2 and 3 of both arms; repeats_analysis.json (revision_repeats_analysis.py)
    ├── revision/humanaudited/   SmartBugs-curated detection samples (annotation comments removed)
    ├── revision/calibration/    the two cue-calibration rounds (plan, status, every run)
    ├── revision/                retention, baselines, dependency completeness, operational views
    ├── exp70/, exploration/, pilot/   development and earlier runs
docs/                            the run browser
```

## Requirements

- Python 3.8+. The slicer and `run_eval.py` use the standard library only; the cue trees need
  `scikit-learn` and `numpy`, the statistics `numpy`, `pandas` and `statsmodels`, the figures `matplotlib`.
- For `run_eval.py`: the [Claude Code](https://claude.com/claude-code) CLI, signed in. No API key is
  read by the scripts. A 200-contract arm costs roughly $15 (AnchorSlice or Cleanup) to $18 (complete source).

The detector call is hermetic: `--tools ""` disables all tool access and `--json-schema` forces a
validated label vector, so the model sees only the prompt. See [PROMPT.md](dive-llm-eval/PROMPT.md).

## Reproducing

All commands run from `dive-llm-eval/`.

```bash
# 1. Inspect AnchorSlice on one contract (no model calls)
python3 -c "import slice_r2,sys; print(slice_r2.render(open('data/src50/19288.sol').read(),'19288'))"

# 2. The four arms of the 200-contract experiment (results already in results/)
python3 run_eval.py --samples results/exp200/samples_200.json --out armA.json --model claude-opus-5 --prompt brief --resume
python3 run_eval.py --samples results/exp200/samples_200.json --out armB.json --model claude-opus-5 --prompt calibrated5 --resume
python3 run_eval.py --samples results/exp200/samples_200.json --out cleanup.json --model claude-opus-5 --prompt calibrated5 --slice --slicer abl2_libraries --resume
python3 run_eval.py --samples results/exp200/samples_200.json --out anchorslice.json --model claude-opus-5 --prompt calibrated5 --slice --slicer slice_r2 --resume

# 3. Statistics for any set of arms (contract-level bootstrap, permutation, GEE)
python3 revision_statistics.py --arms A=armA.json B=armB.json S2=cleanup.json S4=anchorslice.json --margin 0.02 --out stats.json

# 4. Refit the corpus cues, redraw the figures, rebuild the run browser
python3 revision_calib_cues.py
python3 make_figures_r2.py
python3 build_run_browser.py
```

`run_eval.py --resume` continues an interrupted run without repeating completed contracts.

## Data

Contract sources and labels are a subset of **DIVE**, redistributed for reproducibility. DIVE labels
are the consensus of six static analyzers (MAIAN, Mythril, Semgrep, Slither, Solhint, VeriSmart)
mapped to DASP categories 1–8, so they are a tool consensus rather than audited ground truth. Use of
the data is governed by the [Zenodo record](https://doi.org/10.5281/zenodo.18519253); please cite:

> S. J. Alsunaidi, H. Aljamaan, and M. Hammoudeh, "DIVE: A multi-label smart contract vulnerability
> dataset," *Scientific Data*, vol. 13, art. 664, 2026.

`data/DIVE_Raw_Data.zip` (547 MB) is the upstream archive and is git-ignored; re-download it from the
Zenodo record to extract further contracts.

## Authors

Sajad Aghanasiri, Sina Zaker, Alireza Shameli-Sendi — Faculty of Computer Science and Engineering,
Shahid Beheshti University, Tehran, Iran.

## License

Code is released under the [Apache License 2.0](LICENSE). The DIVE data under `dive-llm-eval/data/`
remains under its original license.
