"""Replay one archived CVI program through four local renderers. No model calls."""
from base64 import b64encode
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent
REPOS = ROOT / "repos"
OUT = ROOT / "results"
CVI = REPOS / "cvi-base-harness"
SIZE = 512


class Polygons:
    """Record the polygon calls made by generation_030 in 512px coordinates."""

    def __init__(self):
        self.items = []

    def polygon(self, points, color):
        self.items.append(([(x / 2, y / 2) for x, y in points], "#%02x%02x%02x" % color))


def render_js(items):
    program = """async function render(stage) {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 512;
  stage.append(canvas);
  const ctx = canvas.getContext('2d');
  const polygons = """ + json.dumps(items) + """;
  for (const [points, color] of polygons) {
    ctx.fillStyle = color;
    ctx.beginPath();
    for (const [x, y] of points) ctx.lineTo(x, y);
    ctx.closePath();
    ctx.fill();
  }
}
"""
    js = OUT / "scene.js"
    js.write_text(program)
    subprocess.run(["node", REPOS / "codeimagegen/renderer/render_one.mjs",
                    js, OUT / "codeimagegen.png"], check=True, timeout=90)


def render_mpl(items):
    sandbox = runpy.run_path(str(REPOS / "CoCo/sandbox.py"))["CodeSandbox"]
    program = f"""fig = plt.figure(figsize=(5.12, 5.12), dpi=100)
ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 512), ylim=(512, 0))
ax.set_axis_off()
for points, color in {items!r}:
    ax.add_patch(patches.Polygon(points, facecolor=color, edgecolor='none'))
fig.savefig(os.path.join(output_dir, 'preview.png'), dpi=100)
"""
    (OUT / "scene_mpl.py").write_text(program)
    result = sandbox(temp_dir=str(OUT)).execute(program, item_id="coco")
    if not result["success"] or not result["image_paths"]:
        raise RuntimeError(result["error"] or result["traceback"] or "No CoCo image")


def render_svg(items):
    render = runpy.run_path(str(REPOS / "GenClaw/src/cc_genclaw/tools/"
                                "_code_scene_draft/render.py"))["render_to_png"]
    before, after = [], []
    for points, color in items:
        pairs = " ".join(f"{x},{y}" for x, y in points)
        polygon = f'<polygon points="{pairs}" fill="{color}"/>'
        before.append(polygon)
        # Move only the central square. All other objects retain their coordinates.
        if len(points) == 4 and points[0] == (220, 220):
            polygon = f'<g transform="translate(0 48)">{polygon}</g>'
        after.append(polygon)
    # Rasterize at the same origin before pairing. Chromium can otherwise change
    # triangle-edge antialiasing when rendering the translated right panel.
    panels = []
    for offset, (name, contents) in enumerate((("genclaw", before), ("edit", after))):
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512">\n'
               + "\n".join(contents) + "\n</svg>")
        (OUT / f"{name}.svg").write_text(svg)
        png = OUT / f"{name}.png"
        render(svg, str(png))
        data = b64encode(png.read_bytes()).decode("ascii")
        panels.append(f'<image x="{offset * SIZE}" width="512" height="512" href="data:image/png;base64,{data}"/>')
    pair = ('<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="512">\n'
            + "\n".join(panels) + "\n</svg>")
    (OUT / "pair.svg").write_text(pair)
    render(pair, str(OUT / "pair.png"))


def rgb(name, size=(SIZE, SIZE)):
    with Image.open(OUT / name) as img:
        if img.size != size:
            raise ValueError(f"{name} dimensions: {img.size}")
        return np.array(img.convert("RGB"))


def geometry(img):
    mask = img.max(axis=2) > 100
    labels, count = ndimage.label(mask)
    shapes = []
    for region in ndimage.find_objects(labels):
        rows, cols = region
        fill = float(mask[region].mean())
        if 0.42 < fill < 0.58:
            shape = "triangle"
        elif fill > 0.94 and abs((cols.stop - cols.start) - (rows.stop - rows.start)) <= 2:
            shape = "square"
        else:
            raise ValueError(f"Unexpected component: {region}, fill={fill}")
        shapes.append((shape, (cols.start + cols.stop) / 2, (rows.start + rows.stop) / 2))
    shapes.sort(key=lambda s: (round(s[2] / 100), s[1]))
    if count != 15 or [s[0] for s in shapes].count("triangle") != 10:
        raise ValueError(f"Expected 10 triangles and 5 squares. Found {shapes}")
    return mask, shapes


def verify():
    # Average each 2x2 block in the higher-resolution replay before thresholding.
    ref = rgb("cvi/prediction.png", (1024, 1024)).reshape(512, 2, 512, 2, 3).mean((1, 3))
    target, shapes = geometry(ref)
    rows = {}
    for path in ("codeimagegen.png", "genclaw.png", "exec_coco/preview.png"):
        mask, current = geometry(rgb(path))
        iou = (target & mask).sum() / (target | mask).sum()
        delta = max(max(abs(x-u), abs(y-v)) for (_, x, y), (_, u, v) in zip(shapes, current))
        if iou < 0.97 or delta > 2 or [s[0] for s in shapes] != [s[0] for s in current]:
            raise ValueError(f"Geometry mismatch for {path}: IoU={iou}, delta={delta}")
        rows[path] = dict(triangles=10, squares=5, mask_iou=round(float(iou), 6),
                          max_box_center_error_px=delta)
    before, after, pair = rgb("genclaw.png"), rgb("edit.png"), rgb("pair.png", (1024, 512))
    if not np.array_equal(pair, np.concatenate((before, after), axis=1)):
        raise ValueError("Paired SVG differs from its individual panels")
    expected = before.copy()
    expected[220:292, 220:292] = 0
    expected[268:340, 220:292] = before[220:292, 220:292]
    if not np.array_equal(expected, after):
        raise ValueError("The edit must only move the central square down 48 px")
    rows["pair.png"] = dict(target_shift_y_px=48, other_pixels_changed=0)
    report = json.dumps(rows, indent=2)
    (OUT / "geometry.json").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".runtime/matplotlib"))
    subprocess.run([sys.executable, CVI / "replay_example.py", "--out", OUT / "cvi"], check=True)
    scene = Polygons()
    runpy.run_path(str(CVI / "examples/generation_030.py"))["draw"](scene, 1024, 1024)
    render_mpl(scene.items)
    render_js(scene.items)
    render_svg(scene.items)
    verify()
