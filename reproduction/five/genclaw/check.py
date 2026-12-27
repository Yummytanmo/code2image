"""Exercise the official GenClaw runner using a loopback-only, scripted endpoint."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image
import yaml

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1] / "repos/GenClaw"
WORK = OUT.parents[1] / ".runtime/five/genclaw"
if Path.cwd() != WORK or os.environ.get("PYTHON_DOTENV_DISABLED") != "1":
    raise SystemExit("Use run.sh to start in the dedicated environment")
PROMPT = "Draw 5 red balloons and 3 blue balloons over grass, photorealistic."
assert PROMPT in (REPO / "README.md").read_text()
example = yaml.safe_load((REPO / "config.example.yaml").read_text())
MAIN = example["OPENAI_MODEL_NAME"]
IMAGE = example["GEMINI_I2I_MODEL_NAME"]
events = []
drafts = []
feedback = "Only two blue balloons. Add the missing third blue balloon."


def svg(nblue):
    # Deliberately omit one blue balloon on the first pass.
    shapes = ['<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400">',
              '<rect width="640" height="400" fill="#d9efff"/>',
              '<rect y="335" width="640" height="65" fill="#72ad62"/>']
    for color, y, xs in [("#ea3434", 85, range(80, 561, 120)),
                         ("#1463db", 230, [140, 320, 500][:nblue])]:
        for x in xs:
            shapes.append(f'<path d="M{x} {y+47} q-10 25 0 45" fill="none" stroke="#425676"/>')
            shapes.append(f'<ellipse cx="{x}" cy="{y}" rx="38" ry="47" fill="{color}"/>')
    return "\n".join(shapes + ["</svg>"])


def counts(blob):
    im = Image.open(io.BytesIO(blob)).convert("RGB")
    assert im.size == (640, 400)
    def runs(y, rgb):
        row = [im.getpixel((x, y)) == rgb for x in range(im.width)]
        return sum(hit and not prev for prev, hit in zip([False] + row, row))
    return [runs(85, (234, 52, 52)), runs(230, (20, 99, 219))]


def reply(req):
    def text(s):
        return {"role": "assistant", "content": s}

    def tool(name, **args):
        assert name in [t["function"]["name"] for t in req["tools"]]
        return dict(text(None), tool_calls=[{"type": "function", "id": "call_" + name,
                    "function": {"name": name, "arguments": json.dumps(args)}}])

    msgs = req["messages"]
    content = msgs[-1]["content"]
    log = {"model_label": req["model"]}
    events.append(log)
    if req.get("tools"):
        results = [m["content"] for m in msgs if m["role"] == "tool"]
        if not results:
            log["step"] = "plan → code_scene_draft"
            return tool("code_scene_draft", prompt=PROMPT, self_review=True)
        data = json.loads(results[-1])
        assert data["status"] == "success", data
        if len(results) == 1:
            log["step"] = "plan → i2i"
            assert data["review_verdict"] == "PASS"
            assert Path(data["draft_png_path"]).read_bytes() == drafts[-1]
            return tool("i2i", image_path=data["draft_png_path"], prompt=PROMPT)
        log["step"] = "finish"
        return text("Local fixture completed.")
    if isinstance(content, list):
        urls = [i["image_url"]["url"] for i in content if i["type"] == "image_url"]
        if urls:
            assert len(urls) == 1 and urls[0].startswith("data:image/png;base64,")
            blob = base64.b64decode(urls[0].split(",")[1], validate=True)
            log.update(sha256=hashlib.sha256(blob).hexdigest(), red_blue=counts(blob))
            if req["model"] == IMAGE:
                log["step"] = "i2i → mock echo"
                assert PROMPT in str(content) and blob == drafts[-1] and len(drafts) == 2
                return text(urls[0])
            drafts.append(blob)
            if len(drafts) == 1:
                assert counts(blob) == [5, 2]
                log["step"] = "review → FAIL"
                return text(f"FAIL <feedback>{feedback}</feedback>")
            assert counts(blob) == [5, 3]
            log["step"] = "review → PASS"
            return text("PASS")
    if "Previous SVG code:" in str(content):
        log["step"] = "revise SVG"
        assert feedback in content
        return text(svg(3))
    if "Generate SVG code for:" in str(content):
        log["step"] = "initial SVG"
        return text(svg(2))
    assert len(events) == 1 and PROMPT in str(content)
    log["step"] = "perception"
    return text(json.dumps({"image_intent": PROMPT,
                "planning_needs": [{"need": "spatial_layout_fidelity"}]}))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        msg = reply(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        obj = {"id": "local", "object": "chat.completion", "created": 1,
               "model": events[-1]["model_label"], "choices": [{"index": 0,
               "message": msg, "finish_reason": "tool_calls" if msg.get("tool_calls") else "stop"}]}
        blob = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)


with HTTPServer(("127.0.0.1", 0), Handler) as server:
    def restrict(event, args):
        if event == "socket.connect" and args[1] != server.server_address:
            raise RuntimeError("Non-test connection blocked")
    sys.addaudithook(restrict)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    cfg = {"OPENAI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
           "OPENAI_API_KEY": "local-fixture", "OPENAI_MODEL_NAME": MAIN,
           "CC_GENCLAW_IMAGE_PROVIDER": "gemini_openai", "GEMINI_I2I_MODEL_NAME": IMAGE}
    (WORK / "mock.yaml").write_text(yaml.safe_dump(cfg))
    os.environ.update(GENCLAW_CONFIG_PATH=str(WORK / "mock.yaml"),
                      CC_GENCLAW_RUNS_DIR=str(WORK / "runs"))
    from cc_genclaw.runtime.agent_runner import prepare_agent_run, initialize_perception, run_prompt
    from cc_genclaw.runtime.completion_guard import get_completion_state

    run = prepare_agent_run(max_turns=5)
    perception = initialize_perception(PROMPT, user_image_path=None, session=run.session)
    assert PROMPT in str(perception)
    run_prompt(PROMPT, run)
    server.shutdown()

state = get_completion_state()
assert state.image_produced and state.guard_fired == 0
assert [e["model_label"] for e in events] == [MAIN] * 7 + [IMAGE, MAIN]
assert Path(state.latest_final_path).read_bytes() == drafts[-1]
session = Path(run.session.dir)
assert (session / "trace.jsonl").is_file()
draft_dir = next(session.rglob("step2_draft.png")).parent
for fname, dest, blob in [("step2_draft.png", "draft_initial.png", drafts[0]),
                          ("step3_revise1.png", "draft_revised.png", drafts[1])]:
    assert (draft_dir / fname).read_bytes() == blob
    shutil.copyfile(draft_dir / fname, OUT / dest)
shutil.copyfile(draft_dir / "final.svg", OUT / "draft_revised.svg")
report = {"status": "PASS", "mode": "scripted loopback, no real inference",
          "commit": subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "HEAD"], text=True).strip(),
          "prompt": PROMPT, "requests": events,
          "checks": {"review_feedback_reused": True, "revised_bytes_received_by_i2i": True,
                     "echo_bytes_saved": True, "official_completion_guard_retries": state.guard_fired}}
result = json.dumps(report, ensure_ascii=False, indent=2)
(OUT / "result.json").write_text(result + "\n")
print(result)
