#!/usr/bin/env bash
# One-time network setup for the CPU examples, after fetch.sh. No training.
set -euo pipefail
cd "$(dirname "$0")"
py="$PWD/.runtime/agents/bin/python"
export TORCH_HOME="$PWD/.runtime/torch"
if [[ ! -x "$py" ]]; then uv venv --python 3.12 .runtime/agents; fi
export UV_CACHE_DIR="$PWD/.runtime/cache/uv"
uv pip install --python "$py" --no-deps --index-url https://download.pytorch.org/whl/cpu torch==2.5.1+cpu torchvision==0.20.1+cpu
uv pip install --python "$py" -r requirements-agents.txt
for package in Agent2Figure CEVR/harness/renderers/canvas FigArchitect/src/scientific_fig_agent/assembly 3dcodeverse/harness/runtime_js; do
    npm ci --prefix "agents/$package" --ignore-scripts --no-audit --no-fund
done
"$py" panel_tests.py --fetch
"$py" - <<'PY'
from hashlib import sha256
from pathlib import Path
import torch
from torchvision.models import AlexNet_Weights, VGG16_Weights
folder = Path(torch.hub.get_dir()) / "checkpoints"
folder.mkdir(parents=True, exist_ok=True)
for weights in (AlexNet_Weights.IMAGENET1K_V1, VGG16_Weights.IMAGENET1K_V1):
    path = folder / Path(weights.url).name
    prefix = path.stem.split("-")[-1]
    if not path.exists():
        torch.hub.download_url_to_file(weights.url, str(path), hash_prefix=prefix)
    with path.open("rb") as f:
        digest = sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    if not digest.hexdigest().startswith(prefix):
        raise RuntimeError(f"Unexpected checksum: {path}")
    print(path.name, "OK")
PY
