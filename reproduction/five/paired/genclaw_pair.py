"""Paired GenEval++ pilot with GenClaw's SVG generator, reviewer, renderer and I2ITool.

Fix the routing for these spatial prompts. Use one VLM call for a short layout
plan and SVG, one to inspect the render and at most one to revise. No fixture
fallback or selection among candidate images. Run one GenClaw worker per process.
"""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import re
import shutil
import sys
import time
from unittest.mock import patch
import xml.etree.ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results" / "genclaw"
sys.path.insert(0, str(ROOT / "repos/GenClaw/src"))
sys.path.insert(0, str(HERE.parent))

from genclaw.local import _browser
from cc_genclaw.tools import I2ITool
from cc_genclaw.tools._code_scene_draft import generate as gen
from cc_genclaw.tools._image_gen import core as image_gen


DRAW = """Create a spatial blueprint for a photorealistic image generator. Return
only these two sections:
===LEGEND_START===
A compact JSON list of the required objects, their colors and approximate locations.
===SVG_CODE_START===
A complete static SVG of the layout, beginning with
<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">
and ending with </svg>. Use only g, rect, circle, ellipse, path, line, polygon,
polyline with quoted numeric coordinates, fill and stroke colors. No text, labels,
external content, scripts, styles, gradients, defs, use, comments or animations.
Use recognizable silhouettes with a few defining details per object. Make subjects
large, separated, fully visible and easy to count on a plain light background.
Precisely match each object count, color, relative size and spatial relation. For
two groups with a directional constraint, place all members of each in its own
half with space between the halves. Avoid unrelated props. Keep SVG compact
(under 2400 tokens), drawing every instance explicitly. Do not use markdown."""

_TAGS = {"svg", "g", "rect", "circle", "ellipse", "path", "line", "polygon", "polyline"}
_ATTRS = set(("width height viewBox x y x1 y1 x2 y2 cx cy rx ry r d points fill "
              "stroke stroke-width stroke-linejoin stroke-linecap stroke-dasharray "
              "fill-rule fill-opacity stroke-opacity opacity transform id version").split())


def _static_svg(raw):
    """Re-serialize a small, strictly inert SVG subset before giving it to Chromium."""
    match = re.search(r"<svg\b.*?</svg\s*>", raw, re.S)
    if not match or len(match[0]) > 30000 or "<!" in match[0] or "<?" in match[0]:
        raise ValueError("Missing or unsupported SVG markup")
    root = ET.fromstring(match[0])
    for i, node in enumerate(root.iter()):
        name = node.tag.removeprefix("{http://www.w3.org/2000/svg}")
        if i > 500 or name not in _TAGS or (name == "svg") != (i == 0):
            raise ValueError("Unsupported SVG element or size")
        node.tag = name
        if (node.text or "").strip() or (node.tail or "").strip():
            raise ValueError("Unexpected text in SVG")
        for key, value in node.attrib.items():
            if (key not in _ATTRS or "url" in value.lower()
                    or not re.fullmatch(r"[a-zA-Z0-9#.,% +()_\s-]+", value)):
                raise ValueError(f"Unsupported SVG attribute {key}")
    if any(root.get(k, "").removesuffix("px") != "1024" for k in ("width", "height")):
        raise ValueError("Need a 1024 by 1024 SVG")
    root.set("xmlns", "http://www.w3.org/2000/svg")
    return ET.tostring(root, encoding="unicode")


def _write(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    temp.replace(path)


def _save_image(image, path):
    if image.size != (1024, 1024):
        raise ValueError(f"Wrong paired image dimensions {image.size}")
    temp = path.with_suffix(".tmp")
    image.save(temp, "PNG")
    temp.replace(path)


def run(id, prompt, seed, model, draft_only=False):
    from pair_api import chat, render_flux

    id = str(id)
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", id):
        raise ValueError("Unsafe sample ID")
    out = RESULTS / id
    out.mkdir(parents=True, exist_ok=True)
    metrics = out / "metrics.json"
    spec = dict(id=id, prompt=prompt, seed=seed, model=model, generator="FLUX.2-klein-4B")
    report = json.loads(metrics.read_text()) if metrics.exists() else dict(
        **spec, calls=[], route="GenClaw plan+SVG, review, optional revision, I2ITool",
        direct_prompt=prompt, i2i_prompt=prompt, seconds=0.0)
    if any(report[k] != v for k, v in spec.items()):
        raise ValueError(f"{id} already exists with different inputs")
    if report.get("status") == "ok" and all((out / n).exists() for n in
                                               ("draft.png", "draft.svg", "plain.png", "final.png")):
        return report
    started = time.monotonic()
    report.update(status="running")
    report.pop("error", None)
    _write(metrics, report)

    def llm(*, messages, **kwargs):
        request = messages[-1]["content"]
        images = []
        if isinstance(request, list):
            step = "review"
            uri = next(p["image_url"]["url"] for p in request if p["type"] == "image_url")
            images = [Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1]))).convert("RGB")]
            query = ("Inspect this structural sketch for the following image request. Check visible "
                     "instances of each category, count, color and spatial relations. Ignore rendering "
                     "style. Respond PASS if the constraints hold, otherwise FAIL followed by one "
                     "brief specific correction.\nImage request: " + prompt)
        else:
            step = "revise" if "Previous SVG code:" in request else "plan_svg"
            query = DRAW + "\n\n" + request
        # Preserve raw replies and avoid paying again for a successful step on resume.
        cache = out / f"{step}.json"
        if cache.exists():
            prev = json.loads(cache.read_text())
            if prev["request"] != query:
                raise ValueError(f"Previous {step} request differs")
            answer = prev["response"]
        else:
            t = time.monotonic()
            answer = chat(query, images, model, max_tokens=1024 if images else 4096)
            rec = dict(step=step, seconds=round(time.monotonic()-t, 3), n_images=len(images))
            report["calls"].append(rec)
            _write(cache, dict(**rec, request=query, response=answer))
            _write(metrics, report)
        if images:
            answer = answer.strip().strip("*")
            if not answer.upper().startswith(("PASS", "FAIL")):
                raise ValueError("Reviewer returned neither PASS nor FAIL")
            answer = answer[:4].upper() + answer[4:]
        else:
            svg = _static_svg(answer)
            legend = answer.partition("<svg")[0].split("===LEGEND_START===")[-1].split("===SVG_CODE_START===")[0]
            answer = legend.strip() + "\n===SVG_CODE_START===\n" + svg
        return gen._to_attr_tree({"choices": [{"message": {"content": answer}}]})

    def render_svg(svg, name):
        svg = _static_svg(svg)
        (out / f"{name}.svg").write_text(svg + "\n")
        _browser(svg, out / f"{name}.png")

    def generate(ref):
        t = time.monotonic()
        image = render_flux(id, prompt, ref, seed)
        step = "plain" if ref is None else "final"
        target = out / (step + ".png")
        _save_image(image, target)
        report["calls"].append(dict(step=step, seconds=round(time.monotonic()-t, 3)))
        _write(metrics, report)
        return str(target)

    def i2i(text, refs, *args):
        if text != prompt or len(refs) != 1 or Path(refs[0]).resolve() != out / "draft.png":
            raise ValueError("Unexpected conditioning in GenClaw I2ITool")
        with Image.open(refs[0]) as image:
            return generate(image.convert("RGB"))

    try:
        if not draft_only and not (out / "plain.png").exists():
            generate(None)
        if not report.get("draft_ready") or not (out / "draft.png").exists():
            with patch.object(gen, "_chat_completion", llm), patch.object(gen, "MAX_RETRIES", 1), \
                 patch.object(gen, "MIN_SVG_CHARS", 1):
                scene = gen.generate(prompt, model=model)
                render_svg(scene["svg_code"], "initial")
                verdict = gen.review(prompt, str(out / "initial.png"), model=model, svg_code=scene["svg_code"])
                report.update(review=verdict, revised=not verdict["passed"])
                if not verdict["passed"]:
                    revision = gen.revise(prompt, scene["svg_code"], verdict["feedback"], model=model)
                    render_svg(revision["svg_code"], "draft")
                else:
                    for ext in ("png", "svg"):
                        shutil.copyfile(out / f"initial.{ext}", out / f"draft.{ext}")
                report["draft_ready"] = True
                _write(metrics, report)
        if draft_only:
            report.update(status="prepared")
            return report
        cfg = {"protocol": "paired_flux", "model": report["generator"], "_name": "paired_flux"}
        with patch.object(image_gen, "_load_default_provider", return_value=cfg), \
             patch.dict(image_gen._PROTOCOL_HANDLERS, {"paired_flux": i2i}), \
             patch.object(image_gen, "_MAX_RETRIES", 0):
            response = I2ITool().execute({"prompt": prompt, "image_path": str(out / "draft.png")})
        data = json.loads(response.content)
        if data.get("status") != "success" or Path(data["final_path"]) != out / "final.png":
            raise RuntimeError(data.get("error", "Unexpected I2ITool output"))
        report.update(status="ok")
    except Exception as exc:
        report.update(status="failed", error=type(exc).__name__)
        raise
    finally:
        report["seconds"] = round(report["seconds"] + time.monotonic()-started, 3)
        _write(metrics, report)
    return report
