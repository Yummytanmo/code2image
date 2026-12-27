"""GenClaw Color arm. Reuse the reviewed SVG and its paired direct FLUX result."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import time
from unittest.mock import patch

from PIL import Image
from genclaw_pair import RESULTS, _write, _save_image
from cc_genclaw.tools import I2ITool
from cc_genclaw.tools._format_prompt import core as fmt
from cc_genclaw.tools._image_gen import core as images

INTENT = (
    "Write a concise photographic transformation prompt. Start by asking for a "
    "complete redraw as a photorealistic camera photograph of real physical subjects. "
    "Use the sketch solely to anchor count and spatial layout. Replace every flat fill, "
    "outline and icon with realistic three-dimensional forms, fine natural material "
    "texture, plausible depth, lighting and contact shadows. Keep subjects separately "
    "visible. Explicitly restate exact counts and requested positions. Do not introduce "
    "extra instances, labels or decorative props. Keep the prompt under 120 words."
)


def run(id, prompt, seed, model):
    from pair_api import chat, render_color

    if not re.fullmatch(r"[a-z][0-9]{2}", id):
        raise ValueError("Invalid case id")
    src = RESULTS / id
    out = RESULTS.parent / "color" / id
    out.mkdir(parents=True, exist_ok=True)
    prior = json.loads((src / "metrics.json").read_text())
    spec = dict(id=id, prompt=prompt, seed=seed, model=model)
    if any(prior[k] != v for k, v in spec.items()) or not prior.get("draft_ready"):
        raise ValueError("Reviewed draft inputs differ")
    draft = src / "draft.png"
    spec.update(draft_sha256=hashlib.sha256(draft.read_bytes()).hexdigest(),
                baseline_sha256=hashlib.sha256((src / "plain.png").read_bytes()).hexdigest())
    metrics = out / "metrics.json"
    report = json.loads(metrics.read_text()) if metrics.exists() else dict(
        **spec, direct_prompt=prompt, generator=prior["generator"],
        route="reviewed GenClaw SVG + format_prompt + I2ITool", seconds=0.0)
    if any(report[k] != v for k, v in spec.items()):
        raise ValueError("Color cache does not match the baseline or draft")
    shutil.copyfile(src / "plain.png", out / "plain.png")
    if report.get("status") == "ok" and (out / "final.png").exists():
        return report
    report.update(status="running")
    report.pop("error", None)
    _write(metrics, report)
    start = time.monotonic()
    try:
        # Only the neutral logical filename enters the upstream brief or remote prompt.
        brief = fmt.normalize_brief(dict(original_user_prompt=prompt, image_intent=INTENT,
                                         draft_png_path="draft.png", target_tool="i2i"))
        query = "\n\n".join([fmt.FORMAT_PROMPT_SYSTEM, fmt.brief_to_user_text(brief),
                             "[Attached Image 1] path=draft.png role=" + fmt._path_role("draft.png", brief)])
        record = out / "format.json"
        with Image.open(draft) as im:
            ref = im.convert("RGB")
        if record.exists():
            raw = json.loads(record.read_text())
            if raw["request"] != query:
                raise ValueError("Cached formatter prompt differs")
        else:
            answer = chat(query, [ref], model, max_tokens=1800)
            raw = dict(request=query, response=answer, model=model, image="draft.png",
                       seconds=round(time.monotonic() - start, 3))
            _write(record, raw)
        obj = fmt.parse_json_object(raw["response"])
        if not str(obj.get("final_prompt") or "").strip():
            raise ValueError("Missing formatted prompt")
        payload = fmt._normalize_output(obj, brief)
        final_prompt = payload["final_prompt"]
        if payload["target_tool"] != "i2i" or not re.search(r"photo|camera", final_prompt, re.I):
            raise ValueError("Expected a photographic i2i prompt")
        _write(record, dict(**raw, normalized=payload) if "normalized" not in raw else raw)
        report.update(i2i_prompt=final_prompt, format_seconds=raw["seconds"])
        _write(metrics, report)

        def transport(text, refs, *_):
            if text != final_prompt or refs != [str(draft)]:
                raise ValueError("Unexpected I2ITool conditioning")
            result = render_color(id, text, ref, seed)
            _save_image(result, out / "final.png")
            return str(out / "final.png")

        cfg = dict(protocol="paired_color", model=report["generator"], _name="paired_color")
        with patch.object(images, "_load_default_provider", return_value=cfg), \
             patch.dict(images._PROTOCOL_HANDLERS, {"paired_color": transport}), \
             patch.object(images, "_MAX_RETRIES", 0):
            reply = I2ITool().execute(dict(prompt=final_prompt, image_path=str(draft)))
        result = json.loads(reply.content)
        if result.get("status") != "success" or Path(result["final_path"]) != out / "final.png":
            raise RuntimeError(result.get("error", "Color generation failed"))
        report.update(status="ok")
    except Exception as exc:
        report.update(status="failed", error=type(exc).__name__)
        raise
    finally:
        report["seconds"] = round(report["seconds"] + time.monotonic() - start, 3)
        _write(metrics, report)
    return report
