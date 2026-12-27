#!/usr/bin/env bash
set -euo pipefail
out="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$out/../.." && pwd)"
work="$root/.runtime/five/genclaw"
mkdir -p "$work"
export TMPDIR="$work" UV_CACHE_DIR="$work/cache"
if [[ ! -x "$work/venv/bin/python" ]]; then
    uv venv --python 3.12 "$work/venv"
fi
python="$work/venv/bin/python"
if [[ ! -e "$work/installed.txt" ]] || ! cmp -s "$out/requirements.txt" "$work/installed.txt"; then
    uv pip install --python "$python" -r "$out/requirements.txt"
    cp "$out/requirements.txt" "$work/installed.txt"
fi
browsers="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}"
if [[ ! -d "$browsers/chromium_headless_shell-1200" ]]; then
    browsers="$work/browsers"
    PLAYWRIGHT_BROWSERS_PATH="$browsers" "$python" -m playwright install --only-shell chromium
fi
cd "$work"
exec env -i HOME="$work" TMPDIR="$work" PATH=/usr/bin:/bin LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 PYTHON_DOTENV_DISABLED=1 CUDA_VISIBLE_DEVICES= \
    NO_PROXY=127.0.0.1 PLAYWRIGHT_BROWSERS_PATH="$browsers" \
    LD_LIBRARY_PATH="$root/.runtime/lib/usr/lib/x86_64-linux-gnu" \
    PYTHONPATH="$root/repos/GenClaw/src" "$python" "$out/check.py"
