"""AutoIllustrate v0.5.0 Phase 5 adapter. No SDK, login or checkpoint loader."""
from __future__ import annotations

import importlib.util
import io
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from typing import Callable
from unittest.mock import patch

from PIL import Image

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[1] / "hybrid/AutoIllustrate/scripts/enhance.py"


def run(render: Callable[[str, list[Image.Image]], Image.Image], out: Path) -> Path:
    """Pass the exact upstream prompt and JPEG-decoded input to one local renderer."""
    output = Path(out).resolve()
    if output.suffix.lower() != ".png":
        output = output / "full_figure_enhanced.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    spec = importlib.util.spec_from_file_location("_autoillustrate_phase5", SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError(SCRIPT)
    enhance = importlib.util.module_from_spec(spec)
    with patch.object(sys, "dont_write_bytecode", True), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(enhance)

    def send_local(model, size, quality, img_bytes, img_name, prompt, out_path, workdir):
        output.with_suffix(".prompt.txt").write_text(prompt, encoding="utf-8")
        output.with_suffix(".input.jpg").write_bytes(img_bytes)
        with Image.open(io.BytesIO(img_bytes)) as im:
            image = im.convert("RGB")
        print(f"Local Phase 5 renderer: {len(prompt)} characters, {image.size}, {img_name}")
        result = render(prompt, [image])
        if not isinstance(result, Image.Image):
            raise TypeError("render must return a PIL.Image.Image")
        result.save(out_path, format="PNG")
        return 0

    # Replace the transport before the official CLI dispatches or inspects credentials.
    enhance._call_openai = send_local
    with TemporaryDirectory(dir=output.parent) as temp:
        wk = Path(temp)
        shutil.copyfile(HERE / "fixture-preview.png", wk / "full_figure.png")
        shutil.copyfile(HERE / "full_figure.drawio", wk / "full_figure.drawio")
        summary = (HERE / "figure_summary.md").read_text(encoding="utf-8").strip()
        (wk / "figure_summary.md").write_text(summary, encoding="utf-8")
        args = [str(SCRIPT), "--workdir", temp, "--input", str(wk / "full_figure.png"),
                "--placement", "half-width", "--model", "gpt-image-2.5-sunburst",
                "--quality", "high", "--out", str(output)]
        with patch.object(sys, "argv", args):
            code = enhance._cli()
        if code != 0:
            raise RuntimeError(f"enhance.py failed with exit {code}")
    return output


if __name__ == "__main__":
    # Contract-only test, no real model. Do not retain an identity result as generated art.
    calls = []
    def identity(prompt, images):
        assert len(images) == 1 and images[0].size == (2048, 1152)
        assert images[0].mode == "RGB" and prompt in (HERE / "enhance.log").read_text()
        calls.append(len(prompt))
        return images[0]
    with TemporaryDirectory(dir=HERE) as temp:
        path = run(identity, Path(temp))
        assert calls == [6245] and path.is_file()
        with Image.open(path) as image:
            image.verify()
    print("Local adapter self-test passed. Identity callback only. No model inference.")
