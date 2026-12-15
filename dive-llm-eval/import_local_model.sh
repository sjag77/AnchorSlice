#!/bin/sh
# Import a manually downloaded Qwen2.5-Coder-7B-Instruct GGUF file into Ollama under the
# name the run script uses (qwen2.5-coder:7b). Usage:
#   ./import_local_model.sh ~/Downloads/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf
set -e
F="${1:-$HOME/Downloads/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf}"
[ -f "$F" ] || { echo "file not found: $F"; exit 1; }
pgrep -x ollama >/dev/null || (ollama serve >/tmp/ollama.log 2>&1 &) ; sleep 3
D=$(mktemp -d)
cat > "$D/Modelfile" <<MF
FROM $F
TEMPLATE """{{- if .System }}<|im_start|>system
{{ .System }}<|im_end|>
{{ end }}{{- range .Messages }}<|im_start|>{{ .Role }}
{{ .Content }}<|im_end|>
{{ end }}<|im_start|>assistant
"""
PARAMETER stop "<|im_start|>"
PARAMETER stop "<|im_end|>"
MF
ollama create qwen2.5-coder:7b -f "$D/Modelfile"
ollama run qwen2.5-coder:7b "Reply with the single word OK."
echo "== done: qwen2.5-coder:7b imported"
