#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_PROGRESS_BARS=1 HF_HUB_DISABLE_TELEMETRY=1
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
export PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH="${HOME}/.cache/ms-playwright"
export PYTHONNOUSERSITE=1 TZ=UTC
unset OPENAI_API_KEY ANTHROPIC_API_KEY GEMINI_API_KEY HF_TOKEN
log="five/monitor-$(date +%Y%m%d-%H%M%S).csv"
nvidia-smi -L
nvidia-smi --query-gpu=timestamp,index,memory.used,memory.total --format=csv,noheader,nounits -lms 200 > "$log" &
monitor=$!
finish() {
    kill "$monitor" 2>/dev/null || true
    .runtime/five/gpu/bin/python five/collect.py || true
}
trap finish EXIT
echo "GPU memory log $log time zone $(date +%z)"
.runtime/five/gpu/bin/python five/gpu_pilot.py "$@"
