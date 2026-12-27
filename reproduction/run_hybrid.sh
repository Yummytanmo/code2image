#!/usr/bin/env bash
# Rebuild the image-model inputs and recheck saved pilot outputs without a model call.
set -euo pipefail
cd "$(dirname "$0")"
py="$PWD/.runtime/agents/bin/python"
out="$PWD/results/hybrid"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/.runtime/hybrid"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
mkdir -p "$out"
if ! "$py" -c 'import markdown_to_json' 2>/dev/null; then
    echo 'Install the ComfyBench parser first: uv pip install --python .runtime/agents/bin/python --target .runtime/hybrid markdown_to_json==2.1.2' >&2
    exit 1
fi
"$py" capture_muses.py
"$py" hybrid_checks.py
( cd hybrid/AutoRef
  "$py" -m pytest -q -p no:cacheprovider tests/test_harnesses.py tests/test_splits.py tests/test_search.py ) | tee "$out/autoref-search.log"
( cd hybrid/comfyclaw
  "$py" -m pytest -c /dev/null -q -p no:cacheprovider tests/test_workflow.py ) | tee "$out/comfyclaw.log"
"$py" hybrid/AutoIllustrate/scripts/enhance.py --input results/agents/agent2figure/figure.png \
    --placement full-width --dry-run > "$out/autoillustrate-dry.log" 2>&1
grep -F 'API call skipped' "$out/autoillustrate-dry.log"
