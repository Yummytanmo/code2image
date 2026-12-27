#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
base="$(cd ../.. && pwd)"
cpu="$base/.runtime/five/muses"
mkdir -p logs "$cpu"
if [[ -f "$base/.runtime/lib/usr/lib/x86_64-linux-gnu/libxkbcommon.so.0" ]]; then
  mkdir -p "$cpu/lib"
  cp -nL "$base/.runtime/lib/usr/lib/x86_64-linux-gnu/libxkbcommon.so.0" "$cpu/lib/"
  export LD_LIBRARY_PATH="$cpu/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
export CUDA_VISIBLE_DEVICES='' PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4
if [[ ! -x "$cpu/env/bin/python" ]]; then
  uv --cache-dir "$cpu/cache" venv "$cpu/env" --python python3.10
fi
if [[ ! -f "$cpu/env/lib/python3.10/site-packages/bpy/__init__.so" ]]; then
  wheel="bpy-4.0.0-cp310-cp310-manylinux_2_28_x86_64.whl"
  if [[ ! -f "$cpu/$wheel" ]]; then
    curl -fL --retry 3 -C - "https://download.blender.org/pypi/bpy/$wheel" -o "$cpu/$wheel"
  fi
  sha256sum -c logs/wheel.sha256
  uv --cache-dir "$cpu/cache" pip install --python "$cpu/env/bin/python" \
    "$cpu/$wheel" 'opencv-python-headless==4.10.0.84' 'numpy==1.26.4' 'pillow==11.3.0'
fi
uv --cache-dir "$cpu/cache" pip freeze --python "$cpu/env/bin/python" > logs/versions.txt
if [[ "${1:-}" = "--compare" ]]; then
  "$cpu/env/bin/python" -u compare.py 2>&1 | tee logs/repeat.log
else
  "$cpu/env/bin/python" -u probe.py 2>&1 | tee logs/probe.log
fi
