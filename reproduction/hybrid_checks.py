"""Check the frozen pilot artifacts, inputs and graph wiring. Does not run diffusion."""
from collections import Counter
import copy
import json
import os
from pathlib import Path
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parent
PROJECTS = ROOT / "hybrid"
OUT = ROOT / "results/hybrid"
sys.path[:0] = [str(ROOT / ".runtime/hybrid"), str(PROJECTS / "ComfyBench"), str(PROJECTS / "comfyclaw")]
from utils.parser import parse_code_to_prompt, parse_prompt_to_code
from comfyclaw.workflow import WorkflowManager


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def workflows():
    os.chdir(PROJECTS / "ComfyBench")  # upstream parser loads the node definitions relative to cwd
    root = Path("dataset/benchmark")
    tasks = read(root / "instruction/complete.json")
    counts = Counter(t["modality"] for t in tasks.values())
    assert counts["t2i"] == 44 and counts["i2i"] == 78
    images = {k: t for k, t in tasks.items() if t["modality"] in {"i2i", "t2i"}}
    save("comfy-image-tasks.json", images)
    # Check the author's scribble workflow separately from the example we wrote.
    original = read(root / "workflow/015.json")
    back = parse_code_to_prompt(parse_prompt_to_code(original))
    assert Counter(v["class_type"] for v in back.values()) == Counter(v["class_type"] for v in original.values())
    assert not WorkflowManager.validate(back)
    graph = parse_code_to_prompt((ROOT / "examples/tea.comfy").read_text())
    assert not WorkflowManager.validate(graph)
    assert len(graph) == 10 and graph["7"]["inputs"]["width"] == Image.open(OUT / "tea-canny.png").width
    assert graph["8"]["inputs"]["positive"] == ["6", 0] and graph["8"]["inputs"]["negative"] == ["6", 1]
    assert graph["6"]["inputs"]["image"] == ["4", 0]
    broken = copy.deepcopy(graph)
    del broken["5"]
    assert WorkflowManager.validate(broken)
    save("tea-comfy-api.json", graph)
    return {"modalities": counts, "static_tasks": len(images), "author_scribble_nodes": len(back),
            "custom_tea_nodes": len(graph), "broken_graph_detected": True,
            "inference": "none in this test. API graph only. Not the generator of tea.png."}


def box_iou(a, b, source_wh, output_wh):
    def area(box):
        return (box[2] - box[0]) * (box[3] - box[1])
    scaled = [v * output_wh[i%2] / source_wh[i%2] for i,v in enumerate(a)]
    intersection = 1
    for i in (0,1):
        intersection *= max(0, min(scaled[i+2], b[i+2]) - max(scaled[i], b[i]))
    return round(intersection / (area(scaled) + area(b) - intersection), 3)


def pilot():
    # Approximate visible-object rectangles manually annotated on the two original outputs.
    # These are not detections or official benchmark scores.
    sketch = ROOT / "results/agents/sketch"
    tea = ROOT / "results/agents/3dcodeverse"
    boxes = read(sketch / "verification.json")["component_boxes_xyxy"]
    three = read(tea / "checks.json")["projection"]["table"]
    items = [
        ("genevalpp-41", sketch / "scene.png",
         dict(zip(["clock_top","cat","clock_middle","clock_bottom"], boxes)),
         {"clock_top":[119,30,462,387], "cat":[657,305,1143,876],
          "clock_middle":[122,440,459,791], "clock_bottom":[120,838,460,1190]}),
        ("tea", tea / "table_t0.png", {"teapot":three["teapot_xyxy_px"], "cup":three["cup_xyxy_px"]},
         {"teapot":[132,32,945,689], "cup":[1104,495,1510,803]})
    ]
    results = {}
    for name, src, initial, labels in items:
        source_wh, output_wh = Image.open(src).size, Image.open(OUT / f"{name}.png").size
        for x1,y1,x2,y2 in labels.values():
            assert 0 <= x1 < x2 <= output_wh[0] and 0 <= y1 < y2 <= output_wh[1]
        results[name] = dict(source_wh=source_wh, output_wh=output_wh,
                             source_xyxy=initial, approximate_manual_output_xyxy=labels,
                             approximate_iou={k:box_iou(initial[k],v,source_wh,output_wh) for k,v in labels.items()})
    return results


if __name__ == "__main__":
    prompts = (PROJECTS / "MUSES/dataset/T2I-3DisBench.txt").read_text().splitlines()
    assert len([p for p in prompts if p.strip()]) == 50
    results = dict(muses_prompt_count=len(prompts), comfy=workflows(), pilot=pilot())
    save("checks.json", results)
    print(results["comfy"])
    for k,v in results["pilot"].items():
        print(k, v["approximate_iou"])
