#!/usr/bin/env bash
# 3DCodeVerse runtime only. Set NODE_BIN and PUPPETEER_EXECUTABLE_PATH if necessary.
# One-time setup from reproduction/ (Node >=20.6, existing Chromium):
#   (cd agents/3dcodeverse/harness/runtime_js && npm ci --ignore-scripts --no-audit --no-fund)
set -euo pipefail
cd "$(dirname "$0")"
runtime="$PWD/agents/3dcodeverse/harness/runtime_js"
out="$PWD/results/agents/3dcodeverse"
node_bin="${NODE_BIN:-node}"
if [[ ! -d "$runtime/node_modules/three" || ! -d "$runtime/node_modules/puppeteer" ]]; then
    echo "Install the pinned dependencies first: (cd $runtime && npm ci --ignore-scripts --no-audit --no-fund)" >&2
    exit 1
fi
"$node_bin" -e 'const [a,b]=process.versions.node.split(".").map(Number); if (a<20 || (a===20 && b<6)) throw Error("Set NODE_BIN to Node >= 20.6")'
if [[ -d .runtime/lib/usr/lib/x86_64-linux-gnu ]]; then
    export LD_LIBRARY_PATH="$PWD/.runtime/lib/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
fi
browser="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/.cache/ms-playwright}/chromium_headless_shell-1200/chrome-headless-shell-linux64/chrome-headless-shell"
if [[ -x "$browser" ]]; then
    export PUPPETEER_EXECUTABLE_PATH="${PUPPETEER_EXECUTABLE_PATH:-$browser}"
fi
export C3D_CACHE_DIR="$PWD/.runtime/3dcodeverse" C3D_RENDER_GPU=off C3D_BROWSER_REUSE=off
export TMPDIR="$C3D_CACHE_DIR/tmp"
mkdir -p "$TMPDIR"
# Avoid automatic placement correction so the checks measure the original geometry.
"$node_bin" "$runtime/probe_scene.mjs" --ws "$out" --gpu off --no-settle --compile \
    --out "$out/probe.json" > "$C3D_CACHE_DIR/probe.log" || { cat "$C3D_CACHE_DIR/probe.log" >&2; exit 1; }
"$node_bin" "$runtime/render_scene.mjs" --ws "$out" --out "$out" --gpu off --no-settle \
    --times 0 --width 1152 --height 648 --fps-seconds 0 --no-post
"$node_bin" --import "$runtime/lib/resolve_three.mjs" "$out/verify.mjs"
