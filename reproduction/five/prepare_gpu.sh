#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
base=${CUDA_BASE:-/data/envs/dopcd-coevolution-cu126}
gpu="$PWD/.runtime/five/gpu"
sp="$gpu/lib/python3.12/site-packages"
test -e "$gpu/bin/python" || "$base/bin/python" -m venv --without-pip "$gpu"
echo "$base/lib/python3.12/site-packages" > "$sp/50cluster.pth"
echo "$PWD/.runtime/five/genclaw/venv/lib/python3.12/site-packages" > "$sp/70genclaw.pth"
for f in "$PWD"/.runtime/agents/lib/python3.12/site-packages/{cv2,opencv_python_headless.libs,opencv_python_headless-*.dist-info}; do
  test -e "$sp/${f##*/}" || ln -s "$f" "$sp/"
done
export UV_CACHE_DIR="$PWD/.runtime/five/uvcache"
uv pip install --python "$gpu/bin/python" --no-deps diffusers==0.40.0 scipy==1.18.1 scikit-image==0.26.0 sentencepiece==0.2.3 protobuf==7.37.1 einops==0.8.2 imageio==2.39.0 tifffile==2026.12.12 lazy-loader==0.6
uv pip install --python "$gpu/bin/python" --no-deps torchvision==0.28.0+cu126 --index-url https://download.pytorch.org/whl/cu126
