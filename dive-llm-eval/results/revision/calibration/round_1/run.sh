#!/bin/bash
cd /Users/sj_ag77/AnchorSlice/dive-llm-eval
D=results/revision/calibration/round_1; S0=results/revision/calibration/round_0
for set in tune check; do for m in abl2_libraries slice_r2; do
  /opt/anaconda3/bin/python3 run_eval.py --samples $S0/${set}_samples.json --out $D/${set}_${m}.json --model claude-opus-5 --prompt calibrated5 --slice --slicer $m --resume > $D/${set}_${m}.log 2>&1 &
done; done
wait; echo ROUND1 DONE
