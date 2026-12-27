"""Build the public dashboard from the scored GenEval++ pilot. Requires Pillow."""

import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "reproduction/five/paired"
STATIC = ROOT / "dashboard"
ARMS = {
    "A": ("genclaw", "plain"), "B": ("genclaw", "final"),
    "C": ("formatted", "plain"), "D": ("formatted", "final"),
    "E": ("cap", "plain"), "F": ("cap", "final"),
}
DOWNLOADS = ("cases.json", "comparison.csv", "review_comparison.csv", "runs.csv", "sensitivity.csv")
SCORE_KEYS = ("counts", "note", "count", "position", "photo", "joint", "strict")
HISTORY_KEYS = ("round", "action", "applied_edit_step", "applied_reentry_step", "code_ok")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def picture(out, source, name, expected=None, code=None):
    """Keep the original for download. Verify the RGB hash used during scoring."""
    stem = "assets/" + name
    paths = {"src": stem + ".webp", "full": stem + ".png"}
    with Image.open(source) as image:
        require(image.format == "PNG" and image.width == image.height, f"Unexpected image: {source}")
        rgb = image.convert("RGB")
        if expected is not None:
            digest = hashlib.sha256(str(rgb.size).encode() + rgb.tobytes()).hexdigest()
            require(rgb.size == (1024, 1024) and digest == expected, f"Scored image changed: {source}")
        rgb.thumbnail((640, 640), Image.Resampling.LANCZOS)
        rgb.save(out / paths["src"], "WEBP", quality=85)
    shutil.copyfile(source, out / paths["full"])
    if code:
        # Serve model-generated SVG and Python as inert text.
        paths["code"] = stem + code.suffix + ".txt"
        shutil.copyfile(code, out / paths["code"])
    return paths


def build_case(out, case, rows):
    cid = case["id"]
    spatial = case["tag"] == "spatial_count_attr"
    require(case["tag"] in ("counting", "spatial_count_attr") and spatial == cid.startswith("s"),
            f"{cid}: unexpected tag")
    targets = [item["count"] for item in case["include"]]
    require(len(targets) == (2 if spatial else 1) and set(rows) == set(ARMS), f"{cid}: incomplete case")
    item = {k: case[k] for k in ("id", "original_id", "tag", "prompt", "include")}
    scores = item["scores"] = {}
    results = PILOT / "results"
    for key, (method, variant) in ARMS.items():
        row = rows[key]
        rel = f"{method}/{cid}/{variant}.png"
        require(row["id"] == cid and row["original_id"] == case["original_id"] and row["path"] == rel,
                f"{cid}/{key}: observation does not match file")
        counts, position = row["counts"], row["position"]
        require(len(counts) == len(targets) and all(isinstance(n, int) and n >= 0 for n in counts)
                and (position in (0, 1) if spatial else position is None)
                and row["photo"] in (0, 1), f"{cid}/{key}: invalid labels")
        count = int(counts == targets)
        joint = count * (position if spatial else 1)
        require((row["count"], row["joint"], row["strict"]) == (count, joint, joint * row["photo"]),
                f"{cid}/{key}: inconsistent scores")
        scores[key] = {k: row[k] for k in SCORE_KEYS}
        scores[key].update(picture(out, results / rel, f"{cid}-{key}", row["sha256"]))

    g = results / "genclaw" / cid
    color = read(results / "color" / cid / "metrics.json")
    cap = results / "cap" / cid
    trace = read(cap / "trace.json")
    require(color["prompt"] == trace["prompt"] == case["prompt"] and color["seed"] == trace["seed"] == 42,
            f"{cid}: inconsistent prompts or seeds")
    require(hashlib.sha256((g / "draft.png").read_bytes()).hexdigest() == color["draft_sha256"],
            f"{cid}: mismatched draft")
    item["draft"] = picture(out, g / "draft.png", f"{cid}-draft", code=g / "draft.svg")
    item["colorPrompt"] = color["i2i_prompt"]
    history = [{k: r.get(k) for k in HISTORY_KEYS} for r in trace["history"]]
    edits = [r for r in history if r["code_ok"]]
    require(trace["edits"] == len(edits) and trace["nfe"] == trace["steps"] +
            sum(trace["steps"] - r["applied_reentry_step"] for r in edits), f"{cid}: inconsistent edit trace")
    frames = []
    for edit in edits:
        n = int(edit["round"])
        frames.append(picture(out, cap / f"round{n}_draft.png", f"{cid}-edit-{n}",
                              code=cap / f"round{n}_edit_image.py"))
    if not edits:
        require(rows["E"]["sha256"] == rows["F"]["sha256"], f"{cid}: changed without editing")
        frames.append(picture(out, cap / "film_r1_step42.png", f"{cid}-preview"))
    item["cap"] = dict(edits=len(edits), nfe=trace["nfe"], steps=trace["steps"],
                       history=history, intermediates=frames)
    item["intermediate"] = frames[-1]
    return item


def comparisons(cases):
    """Cross-check published deltas and paired wins against the individual labels."""
    rows = read(PILOT / "comparison.json")
    with (PILOT / "comparison.csv").open(encoding="utf-8", newline="") as f:
        require(list(csv.DictReader(f)) == [{k: str(v) for k, v in row.items()} for row in rows],
                "CSV and JSON comparison files differ")
    groups = {"all": ("count", "joint", "photo", "strict"), "counting": ("count",),
              "spatial_count_attr": ("count", "joint", "position")}
    expected = {(pair, g, m) for pair in ("AD", "EF", "AB", "CD", "AC", "BD")
                for g in groups for m in groups[g]}
    for row in rows:
        pair, group, metric = row["pair"], row["group"], row["metric"]
        expected.remove((pair, group, metric))
        values = {c["id"]: tuple(c["scores"][k][metric] for k in pair)
                  for c in cases if group == "all" or c["tag"] == group}
        n = len(values)
        base, test = map(sum, zip(*values.values()))
        up = [k for k, v in values.items() if v == (0, 1)]
        down = [k for k, v in values.items() if v == (1, 0)]
        totals = dict(n=n, base=base, test=test, base_pct=100 * base / n, test_pct=100 * test / n,
                      delta_pp=100 * (test - base) / n, wins=len(up), losses=len(down),
                      ties=n - len(up) - len(down), improved=" ".join(up), regressed=" ".join(down))
        require(all(row[k] == v for k, v in totals.items()), f"Invalid summary: {pair}/{group}/{metric}")
    require(not expected, f"Missing comparisons: {expected}")
    return rows


def build(out):
    # Never publish the working directory. Stage only reviewed assets and public data.
    (out / "assets").mkdir()
    (out / "downloads").mkdir()
    for path in STATIC.rglob("*"):
        if path.suffix.lower() not in {".html", ".js", ".css", ".svg", ".ico", ".woff2", ".png"}:
            continue
        rel = path.relative_to(STATIC)
        if any(part.startswith(".") for part in rel.parts):
            continue
        require(path.is_file() and not path.is_symlink(), f"Expected a static file: {path}")
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, out / rel)
    require((out / "index.html").is_file(), "Missing dashboard/index.html")
    for name in DOWNLOADS:
        shutil.copyfile(PILOT / name, out / "downloads" / name)
    licenses = ROOT / "third_party_licenses"
    projects = {"GenClaw": "yejy53/GenClaw", "Echo-4o": "yejy53/Echo-4o",
                "Code-as-Pixels": "Hongyang-Du/code_as_pixels"}
    notice = "\n\n".join(
        f"{label}  https://github.com/{repo}\n\n" +
        (licenses / f"{label}.txt").read_text(encoding="utf-8")
        for label, repo in projects.items()
    )
    (out / "downloads/NOTICE.txt").write_text(notice, encoding="utf-8")
    inputs = read(PILOT / "cases.json")
    rows = read(PILOT / "observations.json")
    ids = {f"{k}0{i}" for k in "cs" for i in range(1, 5)}
    require(len(inputs) == 8 and {c["id"] for c in inputs} == set(rows) == ids, "Expected exactly 8 cases")
    cases = [build_case(out, c, rows[c["id"]]) for c in inputs]
    data = json.dumps(dict(cases=cases, comparisons=comparisons(cases)), ensure_ascii=False, separators=(",", ":"))
    (out / "data.js").write_text("window.EXPERIMENT=" + data.replace("<", r"\u003c") + ";\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "_site")
    target = parser.parse_args().out
    with TemporaryDirectory() as scratch:
        site = Path(scratch)
        build(site)
        # Rebuilding into a dirty folder must not publish stale or unrelated files.
        for entry in target.rglob("*"):
            if entry.is_symlink() or (entry.is_file() and not (site / entry.relative_to(target)).is_file()):
                raise ValueError(f"Use a clean output folder. Unexpected file: {entry}")
        shutil.copytree(site, target, dirs_exist_ok=True)
    print(f"Built {target} with 8 verified cases, 48 scored outputs and 48 comparisons.")
