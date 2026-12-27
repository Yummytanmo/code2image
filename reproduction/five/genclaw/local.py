"""Local-model adapter. Fixed GenClaw tool route, no external API or model loader."""
import base64
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from unittest.mock import patch
import xml.etree.ElementTree as ET

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "repos/GenClaw/src"
WORK = ROOT / ".runtime/five/genclaw"
PROMPT = "Draw 5 red balloons and 3 blue balloons over grass, photorealistic."
FINISH = ("Convert this simple sketch to a lifelike outdoor photograph. Keep exactly five "
          "red balloons and three blue balloons floating separately above grass in the same "
          "locations as the reference. Preserve all eight balloons, their colors and scale. "
          "Glossy inflated latex, tied thin strings, daylight, natural sky and meadow, realistic "
          "reflections. Replace every flat fill and outline with photographic texture.")


def _validate_svg(raw):
    """Only allow inert SVG primitives in the official renderer."""
    match = re.search(r"<svg\b.*?</svg>", raw, flags=re.S)
    if not match:
        raise ValueError("The local model returned no complete SVG")
    svg = match.group()
    if len(svg) > 25000 or "<!" in svg or "<?" in svg:
        raise ValueError("Unexpected SVG markup")
    root = ET.fromstring(svg)
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in {
                "svg", "rect", "ellipse", "circle", "line", "path", "polygon", "polyline", "g"}:
            raise ValueError(f"Unsupported SVG element {node.tag}")
        for name, val in node.attrib.items():
            if name not in {"width", "height", "viewBox", "x", "y", "x1", "x2", "y1", "y2",
                            "cx", "cy", "rx", "ry", "r", "d", "points", "stroke", "stroke-width",
                            "fill", "opacity", "transform", "id", "version", "stroke-linecap",
                            "fill-opacity", "stroke-opacity", "stroke-linejoin"}:
                raise ValueError(f"Unsupported attribute {name}")
            if re.search(r"url|:|\\|[<>]", val, re.I):
                raise ValueError("Unexpected SVG attribute value")
    if any(not 256 <= int(root.get(k, 0)) <= 1536 for k in ("width", "height")):
        raise ValueError("Unexpected SVG dimensions")
    return svg


def _browser(code, output_path, code_type="svg", **kwargs):
    """Isolate GenClaw's Playwright dependencies from the inference process."""
    env = dict(HOME=str(WORK), TMPDIR=str(WORK), PATH="/usr/bin:/bin", LANG="C.UTF-8",
               PYTHONPATH=str(SRC), PYTHONDONTWRITEBYTECODE="1", PYTHON_DOTENV_DISABLED="1",
               CUDA_VISIBLE_DEVICES="", LD_LIBRARY_PATH=str(ROOT / ".runtime/lib/usr/lib/x86_64-linux-gnu"))
    paths = [Path(os.getenv("PLAYWRIGHT_BROWSERS_PATH") or Path.home() / ".cache/ms-playwright"),
             WORK / "browsers"]
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(next((p for p in paths if (p / "chromium_headless_shell-1200").is_dir()), paths[-1]))
    command = ("import sys; from cc_genclaw.tools._code_scene_draft.render import render_to_png; "
               "render_to_png(sys.stdin.read(), sys.argv[1])")
    subprocess.run([str(WORK / "venv/bin/python"), "-c", command, str(output_path)],
                   input=code, text=True, env=env, cwd=WORK, check=True, timeout=100)
    return str(output_path)


def run(vlm, render, out: Path):
    """Use a real local VLM for SVG/review and a real local image renderer for i2i.

    Returns the final PNG path. If VLM drafting fails, reuses the named fixture PNG
    and flags that case in local_result.json. The renderer must always actually run.
    """
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(SRC))
    yaml_file = WORK / "local.yaml"
    yaml_file.write_text("{}\n")
    settings = dict(PYTHON_DOTENV_DISABLED="1", GENCLAW_CONFIG_PATH=str(yaml_file),
                    CC_GENCLAW_IMAGE_PROVIDER="gemini_openai", GEMINI_I2I_MODEL_NAME="local-render",
                    OPENAI_MODEL_NAME="local-vlm", MAIN_LLM_MODEL_NAME="local-vlm",
                    CODE_LLM_ENABLED="false", CC_GENCLAW_RUNS_DIR=str(out / "runs"))
    report = {"prompt": PROMPT, "i2i_prompt": FINISH, "route": "code_scene_draft → i2i",
              "dispatch": "fixed tools, compact SVG prompt, max one revision",
              "draft_source": "local_vlm", "calls": []}
    report_file = out / "local_result.json"

    def save():
        report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")

    with patch.dict(os.environ, settings):
        from cc_genclaw.tools import CodeSceneDraftTool, I2ITool
        from cc_genclaw.tools._code_scene_draft import core as scene, generate as gen
        from cc_genclaw.tools._image_gen import core as images
        from cc_genclaw.runtime.session_dir import reset_session_dir
        reset_session_dir(str(out / "runs"))

        def chat(*, messages, **kwargs):
            request = messages[-1]["content"]
            if isinstance(request, list):
                data = next(p["image_url"]["url"] for p in request if p["type"] == "image_url")
                image = Image.open(io.BytesIO(base64.b64decode(data.split(",")[1]))).convert("RGB")
                task = ("Inspect this layout sketch. Ignore realism and focus on counts. "
                        "Are there exactly 5 red and 3 blue balloons over grass? "
                        "Answer only PASS if correct, otherwise FAIL and one brief correction.")
                answer = vlm(task, [image]).strip()
                report["calls"].append({"step": "review", "verdict": answer[:180]})
            else:
                task = (f"{PROMPT} Write only a compact, complete SVG layout for a photo renderer. "
                        'Begin <svg xmlns="http://www.w3.org/2000/svg" width="640" height="400">. '
                        "Use a sky background rectangle and a green grass rectangle at bottom. "
                        "Use 5 red ellipses across the upper row, 3 blue ellipses across the lower "
                        "row. Each ellipse has rx=38 and ry=46, and an explicit red or blue fill. "
                        "Use only rect and ellipse tags, all attributes quoted. No strings, outlines, "
                        "labels, scripts, CSS or gradients. End with </svg>. No other output.")
                if "Previous SVG code:" in request:
                    task += "\n" + request
                answer = _validate_svg(vlm(task, []))
                report["calls"].append({"step": "revise" if "Previous SVG code:" in request else "svg",
                                        "svg_chars": len(answer)})
            save()
            return gen._to_attr_tree({"choices": [{"message": {"content": answer}}]})

        def local_image(prompt, refs, model, cfg):
            assert len(refs) == 1 and Path(refs[0]).resolve() == out / "draft.png"
            with Image.open(refs[0]) as inp:
                source = inp.convert("RGB")
            report["calls"].append({"step": "i2i", "input_size": source.size})
            save()
            result = render(prompt, [source])
            target = images._output_path()
            result.save(target, format="PNG")
            report["output_size"] = result.size
            return target

        try:
            with patch.object(gen, "_chat_completion", chat), patch.object(gen, "MAX_RETRIES", 1), \
                 patch.object(scene, "_MAX_REVISE_ROUNDS", 1), patch.object(scene, "render_to_png", _browser):
                if vlm is None:
                    raise ValueError("No VLM supplied")
                reply = CodeSceneDraftTool().execute({"prompt": PROMPT, "self_review": True})
                draft = json.loads(reply.content)
                if draft.get("status") != "success":
                    raise RuntimeError(draft.get("error", "No draft"))
                path = Path(draft["draft_png_path"])
                report["review_verdict"] = draft["review_verdict"]
                shutil.copyfile(path.parent / "final.svg", out / "draft.svg")
                shutil.copyfile(path, out / "draft.png")
        except Exception as exc:
            report.update(draft_source="pre-rendered fixture", fallback_reason=str(exc)[:400])
            shutil.copyfile(HERE / "draft_revised.png", out / "draft.png")
            shutil.copyfile(HERE / "draft_revised.svg", out / "draft.svg")
        save()
        with patch.dict(images._PROTOCOL_HANDLERS, {"openai_chat": local_image}), \
             patch.object(images, "_MAX_RETRIES", 0):
            reply = I2ITool().execute({"prompt": FINISH, "image_path": str(out / "draft.png")})
        data = json.loads(reply.content)
        if data.get("status") != "success":
            report["error"] = data.get("error")
            save()
            raise RuntimeError(report["error"])
        shutil.copyfile(data["final_path"], out / "final.png")
        report["status"] = "completed"
        save()
        return out / "final.png"
