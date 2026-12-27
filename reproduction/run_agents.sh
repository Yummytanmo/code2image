#!/usr/bin/env bash
# Run fixed programs and official demos. No live API, training, or paid inference.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2
export MPLCONFIGDIR="$PWD/.runtime/matplotlib" TORCH_HOME="$PWD/.runtime/torch"
export NO_PROXY=127.0.0.1,localhost,::1 no_proxy=127.0.0.1,localhost,::1
export PATH="$PWD/.runtime/agents/bin:$PATH"
py="$PWD/.runtime/agents/bin/python"
out="$PWD/results/agents"
mkdir -p "$out"
tests=0
browser=0
full_node=0
for arg in "$@"; do
    case "$arg" in
        --tests) tests=1 ;;
        --browser) browser=1 ;;
        --vitest) full_node=1 ;;
        *) echo "Usage: bash run_agents.sh [--browser] [--tests] [--vitest]" >&2; exit 2 ;;
    esac
done
[[ -x "$py" && -s "$TORCH_HOME/hub/checkpoints/alexnet-owt-7be5be79.pth" ]] ||
    { echo 'Run bash prepare_agents.sh first.' >&2; exit 1; }
[[ -e results/genclaw.png && -e results/edit.svg ]] ||
    { echo 'Run bash run.sh first to create the GenClaw fixture.' >&2; exit 1; }
"$py" cases.py
"$py" agents_demo.py 2>&1 | tee "$out/demos.log"
cp agents/code_as_pixels/LICENSE "$out/code-as-pixels/LICENSE"
"$py" vista_demo.py
( cd agents/CEVR/harness
  "$py" run.py --dry-run --harness all --model astra-6.2 --per-class 10 > "$out/cevr-dry.log" 2>&1 )
( cd agents/Agent2Figure
  if [[ ! -f dist/bin/cli.js ]]; then npm run build; fi
  node dist/bin/cli.js compile examples/video-world-model.spec.json --out-dir "$out/agent2figure" --audit --strict --venue neurips )
( cd agents/FigArchitect
  # The smoke command insists on a new directory, even on a second run.
  PYTHONPATH=src "$py" - "$out" <<'PY'
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
root = Path(sys.argv[1])
dest = root / "figarchitect"
dest.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "sample"
    log = subprocess.check_output([sys.executable, "-m", "scientific_fig_agent.cli", "smoke",
                                   "--output", str(src)], text=True)
    assert json.loads(log)["model_calls"] == 0
    for file in src.iterdir():
        if file.suffix == ".json":
            (dest / file.name).write_text(file.read_text().replace(str(src), str(dest)))
        else:
            shutil.copyfile(file, dest / file.name)
    (root / "figarchitect-smoke.log").write_text(log.replace(str(src), str(dest)))
PY
)
mkdir -p "$out/nature"
cp agents/NaturePanelForge/docs/demo/quick_start_bubble_plot/reproduce_panel.py "$out/nature/"
"$py" "$out/nature/reproduce_panel.py"
"$py" - <<'PY'
import json
from pathlib import Path
from PIL import Image, ImageStat
out = Path('results/agents')
assert '300 jobs' in (out / 'cevr-dry.log').read_text()
assert json.loads((out / 'agent2figure/audit.json').read_text())['passedHard']
for item in ('agent2figure/figure.png', 'figarchitect/final.png', 'nature/reproduce_panel.png'):
    with Image.open(out / item) as img:
        assert max(ImageStat.Stat(img.convert('RGB')).stddev) > 2, item
        print(item, img.size)
assert (out / 'nature/reproduce_panel.pdf').read_bytes().startswith(b'%PDF-')
PY
if (( browser )); then
    bash run_3d.sh
    LD_LIBRARY_PATH="$PWD/.runtime/lib/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" \
        .runtime/venv/bin/python check_studio.py
fi
if (( tests )); then
    [[ -s "$TORCH_HOME/hub/checkpoints/vgg16-397923af.pth" ]] ||
        { echo 'Run bash prepare_agents.sh to get the VGG scoring weights first.' >&2; exit 1; }
    run_unit_suite() (
        cd "agents/$1"
        label="$2"
        shift 2
        PYTHONPATH=src:. "$py" -m pytest -p no:cacheprovider -o addopts='' -q "$@" 2>&1 | tee "$out/$label.log"
    )
    run_unit_suite code_as_pixels code-as-pixels-tests tests
    run_unit_suite FigArchitect figarchitect-tests
    run_unit_suite Vista vista-tests vista/core/tests
    run_unit_suite CEVR/harness cevr-tests tests
    run_unit_suite render-attribution render-attribution tests/test_smoke.py
    "$py" panel_tests.py 2>&1 | tee "$out/nature-tests.log"
fi
if (( full_node )); then
    (cd agents/Agent2Figure && node node_modules/vitest/vitest.mjs run --maxWorkers=2) 2>&1 | tee "$out/agent2figure-vitest.log"
fi
