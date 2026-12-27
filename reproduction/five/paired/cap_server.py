"""LongCat + upstream Code as Pixels filmstrip, served to a single trusted SSH client.

Run from reproduction after sourcing five/a800_env.sh. Set CUDA_VISIBLE_DEVICES=7,
PAIR_TOKEN, PAIR_PORT (local listening port) and VLM_PORT (SSH reverse forward).
No model provider key is needed here. The base image is the exact first pass.
"""
import base64
import gc
import hmac
import http.client
import json
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE / "results" / "cap"
sys.path.insert(0, str(ROOT / "agents/code_as_pixels/src"))
GIB = 1024**3


def validate(data):
    if not isinstance(data, dict):
        raise ValueError
    key = data["id"]
    prompt = data["prompt"]
    seed = data.get("seed", 42)
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", key):
        raise ValueError
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4096:
        raise ValueError
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError
    return key, prompt, seed


def callback(key, task, images, schema, **kwargs):
    payload = dict(id=key, task=task, schema=schema,
                   images=[base64.b64encode(Path(p).read_bytes()).decode("ascii") for p in images])
    conn = http.client.HTTPConnection("127.0.0.1", VLM_PORT, timeout=600)
    try:
        conn.request("POST", "/vlm", json.dumps(payload).encode(),
                     headers={"Content-Type": "application/json", "Authorization": AUTH})
        resp = conn.getresponse()
        if resp.status != 200:
            print("VLM HTTP", resp.status, flush=True)
            raise ConnectionError("VLM callback failed")
        decision = json.loads(resp.read(1024 * 1024))
    finally:
        conn.close()
    if not isinstance(decision, dict) or not set(schema["required"]).issubset(decision):
        raise ValueError("invalid VLM response")
    if "action" in schema["required"] and decision["action"] not in ("EDIT", "ACCEPT_AND_FINISH"):
        raise ValueError("invalid action")
    return decision


class LongCat:
    def __init__(self):
        import torch
        from code_as_pixels.t2i import engine, runner
        if os.environ.get("CUDA_VISIBLE_DEVICES") != "7" or torch.cuda.device_count() != 1:
            raise RuntimeError("Expose only GPU 7")
        self.torch, self.runner, self.engine = torch, runner, engine
        torch.cuda.set_per_process_memory_fraction(40 * GIB / torch.cuda.get_device_properties(0).total_memory)
        self.guard()
        self.model_path = str(Path(os.environ["FIVE_MODELS"]) / "LongCat-Image")
        self.bb = runner.create_backbone("longcat", device="cuda", height=1024, width=1024,
                                         model_path=self.model_path, low_vram=True)

    def guard(self):
        cuda = self.torch.cuda
        gc.collect()
        cuda.empty_cache()
        if cuda.mem_get_info()[0] + cuda.memory_reserved() < 47 * GIB:
            raise RuntimeError("Shared GPU busy")

    def run(self, key, prompt, seed):
        out = RESULTS / key
        report = out / "metrics.json"
        if out.is_symlink():
            return 409, dict(ok=False, error="invalid directory")
        if report.exists():
            previous = json.loads(report.read_text())
            if (previous["prompt"], previous["seed"]) != (prompt, seed):
                return 409, dict(ok=False, error="id already used for a different input")
            if previous.get("ok") and all((out / name).is_file() for name in ("plain.png","final.png","trace.json")):
                return 200, dict(previous, cached=True)
        if out.exists():
            archive = RESULTS.parent / "cap_attempts"
            archive.mkdir(exist_ok=True, parents=True)
            out.rename(archive / f"{key}.{time.time_ns()}")
        out.mkdir(parents=True)
        self.guard()
        self.torch.manual_seed(seed)
        cuda = self.torch.cuda
        cuda.reset_peak_memory_stats()
        started = time.monotonic()
        m = dict(id=key, prompt=prompt, seed=seed, status="running", ok=False, model="LongCat-Image",
                 strategy="filmstrip", gpu=7, low_vram=True, width=1024, height=1024, steps=50, vlm_calls=0)
        self.runner.write_json_atomic(m, report)

        def ask(*args, **kwargs):
            m["vlm_calls"] += 1
            return callback(key, *args, **kwargs)

        try:
            cfg = self.engine.T2IConfig(backbone="longcat", model_path=self.model_path,
                    strategy="filmstrip", vlm_backend="tunnel", height=1024, width=1024, steps=50, seed=seed)
            # Reuse only model weights. Upstream initializes conditioning, noise,
            # trajectory and counters afresh, then saves plain.png before the first VLM call.
            with patch.object(self.runner, "create_backbone", return_value=self.bb), \
                    patch.object(self.engine, "call_vlm", ask):
                trace = self.runner.run_t2i_single(prompt, out, cfg)
            cuda.synchronize()
            m.update(ok=True, status="ok", edits=trace["edits"], nfe=trace["nfe"], tel=trace["tel"],
                     code_failures=sum(h.get("code_ok") is False for h in trace["history"]))
        except Exception as exc:
            m.update(status="failed", error=type(exc).__name__)
            traceback.print_tb(exc.__traceback__)
        finally:
            m.update(seconds=round(time.monotonic() - started, 3),
                     peak_GiB=round(cuda.max_memory_allocated() / GIB, 3),
                     reserved_GiB=round(cuda.max_memory_reserved() / GIB, 3))
            self.runner.write_json_atomic(m, report)
            print(key, m["status"], m.get("error", ""), m["seconds"], "s", flush=True)
        return (200 if m["ok"] else 502), m


LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200, dict(ok=True, busy=LOCK.locked(), gpu=7, model="LongCat-Image"))
        else:
            self.reply(404, dict(ok=False))

    def do_POST(self):
        if self.path != "/run":
            return self.reply(404, dict(ok=False))
        if not hmac.compare_digest(self.headers.get("Authorization","").encode(), AUTH.encode()):
            return self.reply(401, dict(ok=False))
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                raise ValueError
            self.connection.settimeout(30)
            args = validate(json.loads(self.rfile.read(size)))
        except (KeyError, ValueError, OSError):
            return self.reply(400, dict(ok=False, error="invalid id, prompt or seed"))
        if not LOCK.acquire(blocking=False):
            return self.reply(409, dict(ok=False, error="busy"))
        try:
            status, data = MODEL.run(*args)
        except Exception as exc:
            traceback.print_tb(exc.__traceback__)
            status, data = 500, dict(ok=False, error=type(exc).__name__)
        finally:
            LOCK.release()
        self.reply(status, data)


if __name__ == "__main__":
    os.umask(0o077)
    token = os.environ.pop("PAIR_TOKEN")
    if not token:
        raise ValueError("Missing PAIR_TOKEN")
    AUTH = "Bearer " + token
    VLM_PORT = int(os.environ["VLM_PORT"])
    port = int(os.environ["PAIR_PORT"])
    MODEL = LongCat()
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print("READY Code as Pixels", port, flush=True)
        server.serve_forever()
