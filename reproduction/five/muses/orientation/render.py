"""Run the Blender portions of MUSES model_engineer.py without any model loads."""
import ast
import json
import math
import os
from pathlib import Path
import sys

import bpy
import mathutils
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[2] / "hybrid/MUSES"
CODE = SOURCE / "inference_code/model_engineer.py"
ASSET = SOURCE / "3d_model_shop"
OUT = HERE / "views"
OUT.mkdir(exist_ok=True)
LOGS = HERE / "logs"
LOGS.mkdir(exist_ok=True)

# Only import function definitions needed for rendering. Stop before scoring.
tree = ast.parse(CODE.read_text())
defs = {f.name:f for f in tree.body if isinstance(f, ast.FunctionDef)}
init = next(n for n in tree.body if isinstance(n,ast.If) and n.lineno == 367)
setup = [a for a in init.body if 385 <= a.lineno <= 393]
prepare = defs["face_camera_view_indentify"]
prepare.body = [n for n in prepare.body if n.lineno <= 345]
prepare.body.append(ast.Return(value=ast.parse("obj, rotation_euler", mode="eval").body))
render = defs["multi_view_render"]
render.body = render.body[:next(i for i, n in enumerate(render.body) if isinstance(n,ast.With))]
names = ["add_ground_below_object","set_obj_color","scale_and_center_obj"]
src = ast.Module(body=[*(defs[n] for n in names),prepare,render,*setup], type_ignores=[])
ctx = dict(os=os,sys=sys,math=math,bpy=bpy,mathutils=mathutils)
exec(compile(ast.fix_missing_locations(src),str(CODE),"exec"),ctx)
scene = bpy.context.scene
assert scene.render.engine == "CYCLES" and scene.render.resolution_x == scene.render.resolution_y == 512
scene.cycles.samples = 8
scene.cycles.device = "CPU"
scene.cycles.seed = 0
scene.render.threads_mode = "FIXED"
scene.render.threads = 4
mesh = ASSET / "exist_models/0_cat.obj"
obj, angles = ctx[prepare.name](None,None,str(mesh),None,"cat",None,None)
assert len(angles) == 12
records=[]
for i, angle in enumerate(angles):
    ctx[render.name](obj,angle,str(LOGS / f"{i}.log"),str(OUT),"cat",i,None,None)
    path = OUT / f"cat_{i}.png"
    assert Image.open(path).size == (512,512)
    records.append({"view":i,"degrees":[round(math.degrees(d)) for d in angle]})
    print(records[-1])
# A reference-based rendering check, not a CLIP prediction.
def rgb(path):
    return np.asarray(Image.open(path).convert("RGB"),dtype=np.float32)
images = [rgb(OUT / f"cat_{i}.png") for i in range(len(angles))]
checks = {}
for target in sorted((ASSET / "exist_images/0_cat").glob("*.png")):
    ref = rgb(target)
    distances = [float(np.mean(np.abs(pic-ref))) for pic in images]
    checks[target.name] = dict(closest_view=int(np.argmin(distances)), mean_abs_rgb_error=distances)
    print(target.name, "closest view by mean absolute RGB error:", checks[target.name]["closest_view"])
(OUT / "manifest.json").write_text(json.dumps(dict(views=records, comparisons=checks, clip_ran=False),indent=2)+"\n")
