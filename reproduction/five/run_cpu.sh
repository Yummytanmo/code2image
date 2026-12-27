#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 TOKENIZERS_PARALLELISM=false PYTHONDONTWRITEBYTECODE=1
case "${1:-autoref}" in autoref|genclaw|muses) name=${1:-autoref} ;; *) exit 2 ;; esac
mkdir -p "five/$name/cpu"
timeout 1500s nice -n 12 .runtime/five/gpu/bin/python -u five/cpu_klein.py "$name" > "five/$name/cpu/run.log" 2>&1
