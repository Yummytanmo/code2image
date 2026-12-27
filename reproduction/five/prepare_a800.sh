#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
umask 077
source five/a800_env.sh
uv=../umm-runtime/uv
mkdir -p .runtime/five
if [[ ! -x "$python_bin" ]]; then
 "$uv" venv --python /usr/bin/python3 .runtime/five/gpu
fi
sp="$PWD/.runtime/five/gpu/lib/python3.12/site-packages"
echo "$PWD/../umm-runtime/envs/vllm-omni/lib/python3.12/site-packages" > "$sp/50gpu.pth"
mkdir -p .runtime/five/genclaw
if [[ ! -e .runtime/five/genclaw/venv ]]; then
 ln -s ../gpu .runtime/five/genclaw/venv
fi
"$uv" pip install --python "$python_bin" --no-deps --index-url https://pypi.org/simple 'playwright==1.57.0' 'pyee==13.0.0' greenlet python-dotenv
export CUDA_VISIBLE_DEVICES=""
"$python_bin" -u five/preflight.py
