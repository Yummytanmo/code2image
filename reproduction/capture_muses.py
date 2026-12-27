"""Capture MUSES's real Canny input without loading its CUDA-only SD3 at module scope."""
from pathlib import Path
from tempfile import TemporaryDirectory
import ast
import json
import shutil

import cv2
import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parent
OUT = BASE / "results/hybrid"
SRC = BASE / "hybrid/MUSES/inference_code/sd3_controlnet.py"
# Load only the upstream image_generation function. Do not run its top-level batch.
fn = next(n for n in ast.parse(SRC.read_text()).body
          if isinstance(n, ast.FunctionDef) and n.name == "image_generation")
scope = {"cv2": cv2, "Image": Image, "np": np}
exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SRC), "exec"), scope)


class Captured(Exception):
    pass


def observe(prompt, *, control_image, **params):
    assert control_image.mode == "RGB" and control_image.size == (1152, 648)
    channels = np.asarray(control_image)
    assert np.array_equal(channels[:, :, 0], channels[:, :, 1])
    assert set(np.unique(channels)) == {0, 255}
    control_image.save(OUT / "tea-canny.png")
    info = dict(status="stopped before SD3 sampling", prompt=prompt, **params,
                input="results/agents/3dcodeverse/table_t0.png",
                edge_pixels=int(np.count_nonzero(channels[:, :, 0])))
    (OUT / "muses-input.json").write_text(json.dumps(info, indent=2) + "\n")
    raise Captured


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as tmp:
        render = Path(tmp) / "rendering"
        render.mkdir()
        shutil.copyfile(BASE / "results/agents/3dcodeverse/table_t0.png", render / "frame000.png")
        try:
            scope["image_generation"]("Teapot on a trivet to the left of a cup on a saucer",
                                      tmp, observe, 0.7, 1)
        except Captured:
            print("MUSES control image captured. No SD3 inference.")
        else:
            raise RuntimeError("Upstream function did not call the expected pipeline")
