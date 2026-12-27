#!/usr/bin/env bash
# Source on a800-8 from the isolated reproduction directory.
export OMP_NUM_THREADS=4 MKL_NUM_THREADS=4 OPENBLAS_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_PROGRESS_BARS=1 HF_HUB_DISABLE_TELEMETRY=1 TOKENIZERS_PARALLELISM=false
export FIVE_MODELS="$PWD/models" FIVE_QWEN="$PWD/../umm-runtime/models/Qwen3-VL-8B-Instruct"
export PLAYWRIGHT_BROWSERS_PATH="$HOME/.cache/ms-playwright"
export HF_HOME="$PWD/.runtime/hf" PYTHONUNBUFFERED=1 TZ=UTC
export UV_CACHE_DIR="$PWD/.runtime/uv-cache"
unset OPENAI_API_KEY ANTHROPIC_API_KEY GEMINI_API_KEY HF_TOKEN
python_bin="$PWD/.runtime/five/gpu/bin/python"
