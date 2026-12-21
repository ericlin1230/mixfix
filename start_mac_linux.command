#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "============================================"
echo "  MixFix — Local AI Mix Restorer"
echo "============================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[ERROR] Python 3.10+ is required. Install from https://www.python.org/downloads/"
  read -p "Press Enter to exit..."
  exit 1
fi

if [ ! -d ".venv" ]; then
  echo "[1/3] Creating local Python environment (first run only)..."
  python3 -m venv .venv
fi

if [ ! -f ".venv/.mixfix_installed" ]; then
  echo "[2/3] Installing MixFix dependencies (first run only, ~1-2 min)..."
  .venv/bin/python -m pip install --upgrade pip
  .venv/bin/python -m pip install -r requirements.txt
  .venv/bin/python -m pip install pywebview || true

  if command -v nvidia-smi >/dev/null 2>&1; then
    echo "[NVIDIA GPU Detected] Installing GPU AI Stem Separator..."
    .venv/bin/python -m pip install "audio-separator[gpu]"
  else
    echo "[Apple Silicon / CPU] Installing AI Stem Separator..."
    .venv/bin/python -m pip install "audio-separator[cpu]"
  fi

  touch .venv/.mixfix_installed
fi

echo "[3/3] Launching MixFix Studio..."
.venv/bin/python -m mixfix serve --window
