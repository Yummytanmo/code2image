#!/usr/bin/env bash
set -euo pipefail
out=$(cd "$(dirname "$0")" && pwd)
base=$(cd "$out/../.." && pwd)
repo=$base/hybrid/AutoIllustrate
runtime=$base/.runtime/five/autoillustrate
mkdir -p "$runtime"/{tmp,home}
if [[ ${1:-} == --install ]]; then
    export UV_CACHE_DIR="$runtime/uvcache" UV_PYTHON_DOWNLOADS=never TMPDIR="$runtime/tmp"
    uv venv --python 3.12 --allow-existing "$runtime/venv" >"$out/venv.log" 2>&1
    uv pip install --python "$runtime/venv/bin/python" --only-binary :all: --require-hashes -r "$repo/requirements.txt" >"$out/pip.log" 2>&1
    (cd "$repo" && npm ci --ignore-scripts --no-audit --no-fund --cache "$runtime/npmcache") >"$out/npm.log" 2>&1
    shift
fi
[[ -x "$runtime/venv/bin/python" && -x "$repo/node_modules/.bin/tsc" ]] || { echo 'Missing dependencies. Run with --install first.'; exit 1; }
[[ $(git -C "$repo" rev-parse HEAD) == af1c9a43b8cbcf430089882b8f2b0f05ba25b217 ]] || { echo 'Review upstream commit before running.'; exit 1; }
work=$(mktemp -d "$runtime/run.XXXXXX")
git -C "$repo" archive HEAD | tar -xf - -C "$work"
ln -s "$repo/node_modules" "$work/node_modules"
cd "$work"
env -i HOME="$runtime/home" PATH="$runtime/venv/bin:$(dirname "$(command -v node)"):/usr/bin:/bin" TMPDIR="$runtime/tmp" XDG_CACHE_HOME="$runtime/home/.cache" npm_config_cache="$runtime/npmcache" VENV_PY="$runtime/venv/bin/python" AUTOILLUSTRATE_PYTHON="$runtime/venv/bin/python" PYTHONDONTWRITEBYTECODE=1 MPLCONFIGDIR="$runtime/mpl" OUT="$out" /bin/bash -s -- "$@" <<'OFFLINE'
set -euo pipefail
npm run build >"$OUT/build.log" 2>&1
node dist/cli.js --help >"$OUT/help.log" 2>&1
# Never launch a real external coding agent, even if installed later.
if command -v claude >/dev/null; then echo "Refusing to expose agent CLI"; exit 1; fi
doctor=0; cli=0
node dist/cli.js doctor >"$OUT/doctor.log" 2>&1 || doctor=$?
node dist/cli.js examples/ai_scientist_method.tex --prompt "Please make a diagram illustrating the method of our scientific research paper in a single panel." --mode medium --out-dir "$PWD/runs" > "$OUT/cli.log" 2>&1 || cli=$?
echo "doctor=$doctor; generation=$cli" | tee "$OUT/status.log"
[[ $doctor == 1 && $cli == 2 ]]
grep -q 'OPENAI_API_KEY: not set' "$OUT/cli.log"
panel="$PWD/panel"
{
python "$OUT/fixture.py" "$panel" prepare
python scripts/schema.py --validate "$panel/figure.json" --populate-targets
python scripts/compose.py --workdir "$panel" --out-dir "$OUT"
python scripts/lint_math.py "$panel/composite.drawio.template"
python "$panel/generate_composite.py" --bypass-warnings
python "$OUT/fixture.py" "$panel" preview
} > "$OUT/compose.log" 2>&1
pic="$panel/full_figure.png"
python scripts/inspect_panel.py --workdir "$panel" --panel-id method --png "$panel/method.png" --methods examples/ai_scientist_method.tex --dry-run > "$OUT/inspect.log" 2>&1
python scripts/enhance.py --workdir "$panel" --input "$pic" --placement half-width --dry-run > "$OUT/enhance.log" 2>&1
python scripts/verify.py --workdir "$panel" --reference "$pic" --candidate "$pic" --methods examples/ai_scientist_method.tex --dry-run > "$OUT/verify.log" 2>&1
for name in inspect enhance verify; do
    grep -E 'API calls? skipped' "$OUT/$name.log" | tee -a "$OUT/status.log"
done
python "$OUT/local.py" > "$OUT/local-test.log" 2>&1
if [[ ${1:-} == --tests ]]; then
    timeout 120 npm test >"$OUT/test-suite.log" 2>&1
    tail -n 9 "$OUT/test-suite.log"
fi
OFFLINE
