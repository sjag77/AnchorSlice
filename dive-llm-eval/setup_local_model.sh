#!/bin/sh
# One-time setup of the open-weight detector (Reviewer 1: an open-weight LLM).
# Installs Ollama with Homebrew and downloads Qwen2.5-Coder 7B (about 4.7 GB).
# Run it once, with a direct internet connection.
set -e
echo "== 1/3  installing Ollama"
HOMEBREW_NO_AUTO_UPDATE=1 brew install ollama
echo "== 2/3  starting the Ollama server"
(ollama serve >/tmp/ollama.log 2>&1 &) ; sleep 5
echo "== 3/3  downloading qwen2.5-coder:7b (about 4.7 GB)"
ollama pull qwen2.5-coder:7b
echo "== test"
ollama run qwen2.5-coder:7b "Reply with the single word OK."
echo "== done: Ollama and qwen2.5-coder:7b are ready"
