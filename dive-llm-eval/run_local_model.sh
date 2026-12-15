#!/bin/sh
# AnchorSlice with the open-weight detector Qwen2.5-Coder 7B, served locally by Ollama, on the
# 130 held-out DIVE contracts. Run overnight with the laptop on power; caffeinate keeps the Mac
# awake. Resumable: run it again after an interruption and it continues where it stopped.
cd "$(dirname "$0")"
pgrep -x ollama >/dev/null || (ollama serve >/tmp/ollama.log 2>&1 &) ; sleep 3
mkdir -p results/revision/opensource
caffeinate -i /opt/anaconda3/bin/python3 run_eval.py --backend ollama --model qwen2.5-coder:7b \
  --samples results/exp200/samples_130.json \
  --out results/revision/opensource/qwen25coder7b_anchorslice_130.json \
  --prompt calibrated5 --slice --slicer slice_r2 --timeout 1800 --resume \
  2>&1 | tee -a results/revision/opensource/qwen25coder7b_anchorslice_130.log
