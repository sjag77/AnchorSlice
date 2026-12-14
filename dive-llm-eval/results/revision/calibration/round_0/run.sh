#!/bin/bash
cd /Users/sj_ag77/AnchorSlice/dive-llm-eval
for set in tune check; do for m in abl2_libraries slice_r1; do
  /opt/anaconda3/bin/python3 run_eval.py --samples results/revision/calibration/round_0/${set}_samples.json --out results/revision/calibration/round_0/${set}_${m}.json --model claude-opus-5 --prompt calibrated5 --slice --slicer $m --resume > results/revision/calibration/round_0/${set}_${m}.log 2>&1 &
done; done
wait; echo ROUND0 DONE
