"""Build the independent visual-computation report from reviewed public data.

Run after build_dashboard.py. Only _site/visual-pilot/ is written by default.
The same files are included in download.zip for use without an HTTP server.
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import shutil
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "visual-pilot"
STATIC = ("index.html", "style.css", "app.js", "mark.svg")
DATA = ("records.json", "records.csv", "summary.csv", "timing.json")
SCENES = ("V01", "V02", "V03", "V04")
SEEDS = (42, 137)
METRICS = ("layout", "shadow", "mirror", "photo")
# The written interpretation refers to these four counts and whole-image passes.
EXPECTED = {
    "B": (7, 0, 0, 8, 0), "S": (6, 3, 0, 8, 0), "M": (8, 1, 2, 8, 0),
    "SM": (8, 3, 4, 8, 1), "C": (7, 1, 1, 8, 1), "GS": (7, 3, 5, 8, 2),
}
CASES = tuple(itertools.product(SCENES, SEEDS, EXPECTED))


def require(check, message):
    if not check:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file))


def verify_picture(path):
    with Image.open(path) as image:
        require(image.format == "PNG" and image.size == (1024, 1024) and image.mode == "RGB",
                f"Invalid picture: {path.name}")
        image.load()
        require(not image.info, f"Unexpected metadata: {path.name}")
    return hashlib.sha256(path.read_bytes()).digest()


def verify_text(value):
    require(isinstance(value, str) and value.strip() and value.isprintable()
            and value.lstrip()[0] not in "=+-@"
            and not re.search(r"[<>@/\\]|https?:|github_pat_|gh[pousr]_|sk-[a-zA-Z0-9]{12,}", value),
            "Unsafe prompt or judge note")


def verify_records(site, records):
    remaining = set(CASES)
    prompts, hashes = {}, set()
    table = [["scene", "seed", "arm", *METRICS, "mean", "all_pass", "elapsed_s", "guide_s",
              "image", "guide", "sha256", "prompt",
              *(f"{j}_{m}" for j in "abc" for m in (*METRICS, "note"))]]
    for r in records:
        require(set(r) == {"scene", "seed", "arm", "prompt", "image", "guide", "elapsed",
                           "guideTime", "scores", "judges", "sha256"}, "Unexpected trial fields")
        scene, seed, arm = key = (r["scene"], r["seed"], r["arm"])
        require(key in remaining, f"Duplicate or unknown trial: {key}")
        remaining.remove(key)
        require(r["image"] == f"data/images/{scene}-{seed}-{arm}.png"
                and r["guide"] == f"data/guides/{scene}-{arm}.png", f"Wrong asset path: {key}")
        digest = verify_picture(site / r["image"]).hex()
        require(r["sha256"] == digest and digest not in hashes, f"Changed or repeated photo: {key}")
        hashes.add(digest)
        verify_text(r["prompt"])
        require(prompts.setdefault(scene, r["prompt"]) == r["prompt"], f"Prompt changed: {key}")
        require(0 < r["guideTime"] < r["elapsed"] <= 30, f"Invalid timing: {key}")
        scores, judges = r["scores"], r["judges"]
        require(len(judges) == 3, f"Missing judge: {key}")
        for j in judges:
            require(set(j) == {"scores", "note"} and len(j["scores"]) == len(METRICS)
                    and all(type(x) is int and x in (0, 1) for x in j["scores"]), f"Invalid vote: {key}")
            verify_text(j["note"])
        require(scores == [int(sum(v) >= 2) for v in zip(*(j["scores"] for j in judges))],
                f"Invalid majority: {key}")
        values = [*key, *scores, sum(scores) / 4, int(all(scores)), r["elapsed"], r["guideTime"],
                  r["image"], r["guide"], digest, r["prompt"],
                  *(value for j in judges for value in (*j["scores"], j["note"]))]
        table.append(list(map(str, values)))
    require(not remaining, f"Missing trials: {remaining}")
    require(read_csv(site / "data/records.csv") == table, "CSV disagrees with trial data")

    # Guide images are shared across seeds and have no individual digest in records.json.
    manifest = hashlib.sha256()
    for guide in sorted((site / "data/guides").glob("*.png")):
        manifest.update(guide.name.encode())
        manifest.update(verify_picture(guide))
    require(manifest.hexdigest() == "b78882b48c607376a1e3591835ee71b52636d7e6c75b775f92fd1eb04fc51df0",
            "The 24 reviewed guide images have changed")


def verify_summary(site, records, timing):
    table = [["condition", "n", *METRICS, "mean", "all_pass", "median_s"]]
    for arm in (*EXPECTED, "Total"):
        group = [r for r in records if arm in ("Total", r["arm"])]
        counts = [sum(column) for column in zip(*(r["scores"] for r in group))]
        passed = sum(all(r["scores"]) for r in group)
        if arm in EXPECTED:
            require((*counts, passed) == EXPECTED[arm], f"Review published findings for {arm}")
        median = round(statistics.median(r["elapsed"] for r in group), 4)
        table.append(list(map(str, [arm, len(group), *counts, sum(counts) / (4 * len(group)),
                                    passed, median])))
    require(read_csv(site / "data/summary.csv") == table, "CSV summary disagrees with trial data")
    require(tuple(t["scene"] for t in timing) == SCENES, "Incorrect CPU scene list")
    fields = {"mesh_ms", "once_ms", "twice_ms", "saved_ms", "q25_ms", "q75_ms"}
    for t in timing:
        require(set(t) == fields | {"scene", "repetitions"} and t["repetitions"] == 100
                and all(math.isfinite(t[k]) for k in fields)
                and t["q25_ms"] <= t["saved_ms"] <= t["q75_ms"], "Unexpected CPU timing")


def build(site):
    files = [*STATIC, *(f"data/{name}" for name in DATA)]
    files.extend(f"data/images/{scene}-{seed}-{arm}.png" for scene, seed, arm in CASES)
    files.extend(f"data/guides/{scene}-{arm}.png" for scene, arm in itertools.product(SCENES, EXPECTED))
    for name in files:
        src, dest = SOURCE / name, site / name
        require(src.is_file() and src.resolve() == src, f"Missing or linked source: {name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)

    records = json.loads((site / "data/records.json").read_text(encoding="utf-8"))
    timing = json.loads((site / "data/timing.json").read_text(encoding="utf-8"))
    verify_records(site, records)
    verify_summary(site, records, timing)
    with (site / "data.js").open("w", encoding="utf-8") as js:
        for name, rows in (("RECORDS", records), ("TIMING", timing)):
            payload = json.dumps(rows, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
            js.write(f"window.PILOT_{name} = {payload};\n")
    with ZipFile(site / "download.zip", "w", compression=ZIP_STORED) as archive:
        for name in [*files, "data.js"]:
            archive.write(site / name, name)


def publish(target):
    require(not target.is_symlink(), "Use a dedicated output directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        site = Path(temp)
        build(site)
        # Reject stale files instead of incorporating results from an older deployment.
        for entry in target.rglob("*"):
            relative = entry.relative_to(target)
            require(not entry.is_symlink() and (site / relative).exists(),
                    f"Use a clean output folder. Unexpected entry: {relative}")
        shutil.copytree(site, target, dirs_exist_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "_site" / "visual-pilot")
    directory = parser.parse_args().out
    publish(directory)
    print(f"Built {directory} with 48 scored photos, 24 guides and an offline ZIP.")
