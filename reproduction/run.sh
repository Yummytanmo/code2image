#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
if [[ -d .runtime/lib/usr/lib/x86_64-linux-gnu ]]; then
    export LD_LIBRARY_PATH="$PWD/.runtime/lib/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
browser="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}/chromium_headless_shell-1200/chrome-headless-shell-linux64/chrome-headless-shell"
if [[ -x "$browser" ]]; then
    export PUPPETEER_EXECUTABLE_PATH="${PUPPETEER_EXECUTABLE_PATH:-$browser}"
fi
python=.runtime/venv/bin/python
"$python" cases.py
"$python" smoke.py
if [[ "${1:-}" == "--tests" ]]; then
    GRPO_BROWSER_TEST=1 node --test repos/codeimagegen/renderer/*.test.mjs \
        | tee results/codeimagegen-tests.txt
fi
