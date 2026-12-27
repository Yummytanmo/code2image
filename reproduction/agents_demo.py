"""Offline adapters for four author toolchains. Only fixed, checked-in examples."""
import asyncio
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage

BASE = Path(__file__).resolve().parent
ROOT = BASE / "results"
OUT = ROOT / "agents"
os.environ.setdefault("TORCH_HOME", str(BASE / ".runtime/torch"))
for path in ("code_as_pixels/src", "render-attribution", "CEVR/harness", "SketchDirector", "Hint2Gen"):
    sys.path.insert(0, str(BASE / "agents" / path))


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def example(filename, key, value):
    return next(d for d in map(json.loads, (ROOT / filename).read_text().splitlines()) if d[key] == value)


async def cevr(folder):
    from core.config import load_config
    from renderers.base import get_renderer_class
    cfg = load_config()
    task = example("geneval2-60.jsonl", "case_id", "geneval2-0024-00")
    assert task["prompt"] == "two blue cars"
    session = get_renderer_class("canvas2d")(cfg["renderers"]["canvas2d"], cfg["canvas"], seed=task["seed"]).new_session()
    images = []
    for i, fn in enumerate(("cars.js", "cars-second.js"), 1):
        r = await session.step([(BASE / "examples" / fn).read_text()], i)
        assert [b.status for b in r.blocks] == ["ok"], r.blocks
        path = folder / f"turn{i}.png"
        path.write_bytes(r.png)
        images.append(np.array(Image.open(path).convert("RGB"), dtype=int))
    filename, code = session.final_source()
    (folder / filename).write_text(code)
    # Synthetic color-mask checks only. The official questions require a VQA judge.
    def counts(img):
        red, green, blue = img.transpose(2, 0, 1)
        mask = (blue > red + 65) & (blue > green + 30)
        return [int(mask[:256].sum()), int(mask[256:].sum())]
    first, second = map(counts, images)
    drift = int(np.any(images[0][:256] != images[1][:256], axis=2).sum())
    assert first[0] > 10000 and first[1] == 0 and second[1] > 10000 and drift == 0
    return dict(input=task, mode="fixed JS via CEVR Canvas2D", **session.export_state(),
                blue_pixels_top_bottom=[first, second], turn2_top_changed_pixels=drift)


def studio(folder):
    from code_as_pixels.studio.server import create_builtin_demo_tree, create_builtin_ti2i_demo_tree
    from code_as_pixels.t2i.tree import export_standalone_html
    report = {"mode": "official built-in illustrations, no diffusion"}
    for kind, demo in (("t2i", create_builtin_demo_tree), ("ti2i", create_builtin_ti2i_demo_tree)):
        with tempfile.TemporaryDirectory() as tmp:
            src = demo(Path(tmp) / kind)
            data = json.loads((src / "tree.json").read_text())
            html = export_standalone_html(src, folder / f"{kind}.html").read_text()
            assert "window.__CAP_STATIC_TREE__" in html and "data:image/png;base64," in html
            report[kind] = {k: v.get("author") for k, v in data["branches"].items()}
            assert len(report[kind]) >= 3
    return report


def attribution(folder):
    from agent.tools.session import Session
    shutil.copyfile(ROOT / "genclaw.png", folder / "input.png")
    shutil.copyfile(ROOT / "edit.svg", folder / "program.svg")
    session = Session(str(folder))
    before, path = session.render()
    assert path
    # A fixed query illustrates source attribution. The actual patch is inferred by findings().
    source = session.who_draws(256, 319)
    line = int(re.search(r"line (\d+)", source).group(1))
    fit = session.fit(line=line)
    findings = session.findings(as_json=True)
    save(folder / "findings.json", findings)
    patch = next(f for f in findings if f.get("line") == line and f["status"] == "verified" and f["op"] == "geom")
    svg = session.read()
    for edit in patch["pairs"]:
        assert svg.count(edit["old"]) == 1
        svg = svg.replace(edit["old"], edit["new"], 1)
    (folder / "fixed.svg").write_text(svg)
    after, path = session.render("fixed.svg", "fixed.png")
    assert path
    target, initial, final = [np.asarray(Image.open(folder / fn).convert("RGB"), dtype=float)
                              for fn in ("input.png", "render.png", "fixed.png")]
    def mae(img):
        return float(np.abs(img - target).mean() / 255)
    changes = np.any(initial != final, axis=2)
    changes[220:340, 220:292] = False
    assert mae(final) < mae(initial) and not changes.any() and line == 10
    assert np.array_equal(target[220:340, 220:292], final[220:340, 220:292])
    return dict(mode="official CPU tools, verified geometry patch", source=source, fit=fit,
                before=before, after=after, normalized_mae=[mae(initial), mae(final)],
                outside_changed_pixels=int(changes.sum()), patch_line=line)


def sketch(folder):
    from sketchdirector.generation.sketch_app import SketchApp
    from reason2gen_hint.svg_ops import parse_svg_shapes, rasterize_mask
    from sketch_objects import clock, cat
    task = example("genevalpp-28.jsonl", "original_id", 41)
    assert "three clocks on the left" in task["prompt"] and "cats on the right" in task["prompt"]
    objects, hints = [], []
    for idx, (x, y) in enumerate([(122, 86), (122, 256), (122, 426), (372, 256)]):
        if idx < 3:
            name, w, h = f"clock{idx + 1}", 144, 144
            body = clock(idx)
            hints.append(f'<circle cx="{x}" cy="{y}" r="68" fill="#2c7787"/>')
        else:
            name, w, h, body = "cat", 224, 264, cat
            hints.append(f'<rect x="{x-112}" y="{y-132}" width="224" height="264" fill="#e99345"/>')
        asset = folder / f"{name}.svg"
        asset.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}">{body}</svg>')
        objects.append(dict(object_id=name, x=x, y=y, raw_w=w, raw_h=h, bg_svg_path=str(asset), scale=1.0))
    # Use the unmodified compositor only, without initializing any API client.
    app = SketchApp.__new__(SketchApp)
    app.rebuild_official_canvas(objects, str(folder / "scene.png"), str(folder / "scene.svg"), canvas_size=512)
    simple = '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512">' + ''.join(hints) + '</svg>'
    (folder / "hint.svg").write_text(simple)
    shapes, size = parse_svg_shapes(simple)
    mask = rasterize_mask(shapes, size)
    Image.fromarray(mask).save(folder / "hint-mask.png")
    with Image.open(folder / "scene.png") as pic:
        assert pic.mode == "RGBA" and pic.size == size == (512, 512)
        alpha = np.array(pic)[:, :, 3]
    def boxes(array):
        labels, _ = ndimage.label(array >= 128)
        return [[x.start, y.start, x.stop, y.stop] for y,x in ndimage.find_objects(labels)
                if (x.stop-x.start)*(y.stop-y.start) > 500]
    def count_regions(array):
        bb = boxes(array)
        return [sum(x2 <= 256 for x1,y1,x2,y2 in bb), sum(x1 >= 256 for x1,y1,x2,y2 in bb)]
    assert len(shapes) == 4 and len(boxes(alpha)) == len(boxes(mask)) == 4
    assert count_regions(mask) == count_regions(alpha) == [3, 1]
    assert count_regions(alpha[:, ::-1]) == [1, 3]
    return dict(input=task, mode="fixed object SVGs and positions", component_boxes_xyxy=boxes(alpha),
                left_right=count_regions(alpha), mirrored_control=count_regions(alpha[:, ::-1]),
                hint_left_right=count_regions(mask))


if __name__ == "__main__":
    jobs = {"cevr": cevr, "attribution": attribution, "code-as-pixels": studio, "sketch": sketch}
    for name in sys.argv[1:] or jobs:
        folder = OUT / name
        folder.mkdir(parents=True, exist_ok=True)
        fn = jobs[name]
        result = asyncio.run(fn(folder)) if asyncio.iscoroutinefunction(fn) else fn(folder)
        save(folder / "verification.json", result)
        print(f"{name} OK  {folder.relative_to(BASE)}/verification.json", flush=True)
