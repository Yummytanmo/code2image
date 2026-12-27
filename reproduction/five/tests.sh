#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py="$PWD/.runtime/agents/bin/python"
out="$PWD/five"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
export no_proxy=127.0.0.1,localhost,::1 NO_PROXY=127.0.0.1,localhost,::1
export AUTOREF_OUTPUTS="$PWD/.runtime/five/autoref"
(cd hybrid/AutoRef; "$py" -m pytest -q -rs -p no:cacheprovider tests) | tee "$out/autoref/tests.log"
(cd agents/code_as_pixels; PYTHONPATH=src "$py" -m pytest -q -p no:cacheprovider tests) | tee "$out/code_as_pixels/tests.log"
bash five/genclaw/run.sh
bash five/autoillustrate/run.sh --tests
bash five/muses/run.sh
