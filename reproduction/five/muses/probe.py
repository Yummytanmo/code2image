"""MUSES on CPU using its original cat mesh and explicit fixture metadata."""
import ast
import hashlib
import json
import os
from pathlib import Path
import random
import runpy
import shutil
import sys
from tempfile import TemporaryDirectory

os.environ["CUDA_VISIBLE_DEVICES"] = ""
import bpy
import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "hybrid/MUSES"
WORK = ROOT / ".runtime/five/muses"
CODE = SRC / "inference_code"
OBJ = SRC / "3d_model_shop/exist_models/0_cat.obj"
PROMPT = (HERE / "prompt.txt").read_text().strip()
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
random.seed(0)
scene = bpy.context.scene
scene.cycles.device = "CPU"
scene.cycles.samples = 8
scene.cycles.seed = 0
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
print("Blender", bpy.app.version_string, "Cycles", scene.cycles.device, scene.cycles.samples, "samples")

class StopBeforeGeneration(Exception):
    """A real call to SD3 is deliberately out of scope for this CPU test."""

def capture(text, *, control_image, **kwargs):
    assert text == PROMPT and control_image.size == (1024, 1024)
    pixels = np.array(control_image)
    assert control_image.mode == "RGB" and np.all(pixels == pixels[:, :, :1])
    assert set(np.unique(pixels)) == {0, 255}
    n_left = int(np.count_nonzero(pixels[:, :512, 0]))
    n_right = int(np.count_nonzero(pixels[:, 512:, 0]))
    assert min(n_left, n_right) > 100, "Expected visible contours on both sides"
    control_image.save(OUT / "canny.png")
    info = dict(prompt=text, blender=bpy.app.version_string, device=scene.cycles.device,
                samples=scene.cycles.samples, mesh=str(OBJ.relative_to(SRC)),
                mesh_sha256=hashlib.sha256(OBJ.read_bytes()).hexdigest(),
                condition_size=control_image.size, edge_pixels=[n_left,n_right],
                metadata="manual fixture, not model output", inference=False, **kwargs)
    print(json.dumps(info, indent=2))
    (OUT / "check.json").write_text(json.dumps(info, indent=2) + "\n")
    raise StopBeforeGeneration

def main(work):
    # The upstream renderer uses ../output relative to the execution directory.
    io_dir = work / "inference_code"
    io_dir.mkdir()
    os.chdir(io_dir)
    (io_dir / "prompts.txt").write_text(PROMPT + "\n")
    task = work / "output/obj_output_cpu" / ("1_" + PROMPT)
    (task / "obj").mkdir(parents=True)
    layout = []
    for name, left in [("A", 0.095), ("B", 0.515)]:
        shutil.copy2(OBJ, task / "obj" / (name + "_cat.obj"))
        layout.append({"cat " + name: dict(name="cat", width=0.39, height=0.4, left=left,
                         top=0.30, depth=0.0, camera="front view", orientation="right" if name == "A" else "left")})
    for file, data in [("entity_info.json",layout), ("default_orientation_info.json",[[0,0,0]]*2)]:
        (task / file).write_text(json.dumps(data, indent=2) + "\n")
        shutil.copyfile(task / file, OUT / file)
    sys.argv = ["render_image.py","prompts.txt","cpu",""]
    try:
        runpy.run_path(str(CODE / "render_image.py"), run_name="__main__")
    finally:
        if Path("blender.log").exists():
            shutil.copyfile("blender.log", HERE / "logs/blender.log")
    assert len([o for o in scene.objects if o.type == "MESH"]) == 2
    frame = task / "rendering/frame000.png"
    depth, = (task / "rendering/depth").glob("*.png")
    for src, filename in [(frame, "frame000.png"), (depth, "depth.png")]:
        pic = cv2.imread(str(src), cv2.IMREAD_UNCHANGED)
        assert pic.shape[:2] == (1024,1024)
        assert np.ptp(pic[:,:,0]) > 0, filename + " blank"
        print(filename, pic.shape, pic.dtype, int(pic[:,:,0].min()), int(pic[:,:,0].max()))
        shutil.copyfile(src, OUT / filename)
    # The source loads CUDA models at module scope. Run the unmodified function only.
    code = CODE / "sd3_controlnet.py"
    fn = next(n for n in ast.parse(code.read_text()).body
              if isinstance(n, ast.FunctionDef) and n.name == "image_generation")
    scope = {"cv2":cv2, "Image":Image, "np":np}
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(code),"exec"),scope)
    try:
        scope["image_generation"](PROMPT, str(task), capture, 0.7, 1)
    except StopBeforeGeneration:
        print("PASS: CPU rendering and Canny preparation only. No image model called.")
    else:
        raise RuntimeError("Expected SD3 handoff was not observed")

if __name__ == "__main__":
    with TemporaryDirectory(dir=WORK) as temp:
        try:
            main(Path(temp))
        finally:
            os.chdir(HERE)
