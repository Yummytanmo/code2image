#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$(cd ../../.. && pwd)"
cpu="$base/.runtime/five/muses"
mkdir -p logs
export LD_LIBRARY_PATH="$cpu/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES='' OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1
"$cpu/env/bin/python" -u render.py 2>&1 | tee logs/run.log
