"""Export the published images, votes and score tables for the second experiment."""

import csv
import json
import re
import shutil
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/visual-computation-pilot/round2"
PUBLIC = ROOT / "visual-pilot/round2"


def load(name):
    return json.loads((SOURCE / name).read_text(encoding="utf-8-sig"))


def write_table(name, rows):
    with (PUBLIC / name).open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def review(row, fields, votes):
    judges = []
    for label, judge in zip("ABC", row["judges"], strict=True):
        scores = dict(zip(fields, judge["scores"], strict=True))
        if set(scores.values()) - {0, 1}:
            raise ValueError(row["image"])
        judges.append({"scores": judge["scores"], "note": judge["note"]})
        votes.append({
            "batch": row["batch"], "number": row["number"], "scene": row["scene"],
            "seed": row["seed"], "arm": row["arm"], "judge": label,
            **dict.fromkeys(["L", "S", "M", "P", "D", "DM"], ""), **scores,
            "note": judge["note"], "image": row["image"],
        })
    majority = [int(sum(column) >= 2) for column in zip(*(j["scores"] for j in judges))]
    if majority != row["scores"]:
        raise ValueError(f"Vote mismatch for {row['image']}")
    return {"batch": row["batch"], "number": row["number"],
            "scores": majority, "judges": judges}


def export():
    PUBLIC.mkdir(exist_ok=True)
    trials, votes, assets = {}, [], set()
    for row in load("results.json") + load("direct.json") + load("extra.json"):
        path = row["image"]
        if path in trials:
            raise ValueError(f"Duplicate image {path}")
        record = {k: row[k] for k in (
            "scene", "seed", "arm", "image", "guide", "prompt", "elapsed", "guideTime"
        )}
        record["quality"] = review(row, "LSMP", votes)
        trials[path] = record
        assets.add(path)
        if row["guide"]:
            assets.add(row["guide"])

    for row in load("details.json"):
        record = trials[row["image"]]
        if "detail" in record or record["quality"]["scores"] != row["originalScores"]:
            raise ValueError(f"Inconsistent detail review for {row['image']}")
        record["detail"] = review(row, ("D", "DM"), votes)

    keys = load("detail-key.json")
    matching = []
    with (SOURCE / "detail-blind/votes.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            scene, seed, answer = keys[row["id"]]
            matching.append({"id": row["id"], "scene": scene, "seed": seed,
                             "choice": row["choice"], "answer": answer, "note": row["note"]})

    if (len(trials), len(votes), len(matching)) != (120, 504, 8):
        raise ValueError("Incomplete round 2 ratings")
    if len(assets) != 148 or sum(p.startswith("images/") for p in assets) != 112:
        raise ValueError("Expected 112 outputs and 36 guides")
    digests = {row["image"]: row["sha256"] for row in
               load("results.json") + load("direct.json") + load("extra.json")}
    for name in sorted(assets):
        if not re.fullmatch(r"(?:images|guides)/V0[1-4]-[A-Za-z0-9-]+\.png", name):
            raise ValueError(f"Unexpected asset {name}")
        source = SOURCE / name
        if name in digests and sha256(source.read_bytes()).hexdigest() != digests[name]:
            raise ValueError(f"Image changed since review: {name}")
        (PUBLIC / name).parent.mkdir(exist_ok=True)
        shutil.copyfile(source, PUBLIC / name)

    # Classic local scripts work on file:// without fetching data or starting a server.
    payload = {"trials": list(trials.values()), "matching": matching}
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (PUBLIC / "data.js").write_text(f"const round2 = {data};\n", encoding="utf-8")
    write_table("votes.csv", votes)
    write_table("matching.csv", matching)
    for name in ("summary.csv", "effects.csv", "details.csv"):
        shutil.copyfile(SOURCE / name, PUBLIC / name)
    shutil.copyfile(PUBLIC.parent / "mark.svg", PUBLIC / "mark.svg")


if __name__ == "__main__":
    export()
