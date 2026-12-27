"""Create separate GenEval++ and GenEval2 selections without leaking answers."""
from collections import Counter
import json
from pathlib import Path
import random
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
DATA = ROOT / "data/VS-Code-Bench"


def write_jsonl(name, rows):
    with (OUT / name).open("w", encoding="utf-8") as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)


def geneval_plus():
    base = ROOT / "eval/Echo-4o/test_scripts"
    with (base / "Geneval++.jsonl").open() as f:
        rows = list(map(json.loads, f))
    if [r["prompt"] for r in rows] != (base / "Geneval++.txt").read_text().splitlines():
        raise ValueError("Mismatched GenEval++ text and scoring order")
    tags = Counter(r["tag"] for r in rows)
    if len(tags) != 7 or set(tags.values()) != {40}:
        raise ValueError(tags)
    rng = random.Random(42)
    sample = []
    for tag in sorted(tags):
        sample.extend(rng.sample([i for i, r in enumerate(rows) if r["tag"] == tag], 4))
    sample.sort()
    write_jsonl("genevalpp-28.jsonl", (
        dict(image=f"{n}.jpg", original_id=i+1, prompt=rows[i]["prompt"])
        for n, i in enumerate(sample, 1)
    ))
    write_jsonl("genevalpp-28-meta.jsonl", (rows[i] for i in sample))
    print("GenEval++: 280 matched prompts. Pilot: 4 per tag, 28 total.")


def geneval2():
    bench = ROOT / "repos/VS-Code-Bench/bench.py"
    # The macro entry point calls verify() before recomputing aggregate scores.
    report = subprocess.check_output(
        [sys.executable, bench, "macro", "--data", DATA], text=True
    )
    (OUT / "vs-code-bench.txt").write_text(report)
    print(report.splitlines()[0])

    # Both projects' loaders verify the original bundles before the join.
    loader = runpy.run_path(str(ROOT / "repos/codeimagegen/grpo/t2i/eval/cases.py"))
    _, cases = loader["load"](("bench",))
    prompts = [c for c in cases if c["benchmark"] == "geneval2"]
    official = ROOT / "repos/codeimagegen/third_party/GenEval2/geneval2_data.jsonl"
    with official.open() as f:
        for base, case in zip(map(json.loads, f), prompts, strict=True):
            if any(case[k] != v for k, v in base.items()):
                raise ValueError(f"GenEval2 mismatch: {case['case_id']}")
    with (DATA / "tasks-image.jsonl").open() as f:
        image = [x for x in map(json.loads, f) if x["source"] == "geneval2"]
    lookup = {x["prompt"]: x["uid"] for x in image}
    shared = [c for c in prompts if c["prompt"] in lookup]
    if not (len({c["prompt"] for c in shared}) == len(shared) == len(lookup) == len(image) == 60):
        raise ValueError("Expected 60 unique one-to-one GenEval2 prompt matches")
    write_jsonl("geneval2-60.jsonl", (
        {k: c[k] for k in ("case_id", "prompt", "seed")} for c in shared
    ))
    write_jsonl("geneval2-60-meta.jsonl", (
        dict(case_id=c["case_id"], uid=lookup[c["prompt"]],
             skills=c["skills"], vqa_list=c["vqa_list"]) for c in shared
    ))
    tags = Counter(skill for c in shared for skill in set(c["skills"]))
    print(f"CodeImageGen: {len(cases)} checked. GenEval2: {len(prompts)}.")
    print("Shared prompts:", len(shared), "per-skill counts:", dict(sorted(tags.items())))


def other_benchmarks():
    for suffix in ("", "_zh"):
        with (ROOT / f"eval/X-Omni/textbench/text_prompts{suffix}.jsonl").open() as f:
            text_cases = list(map(json.loads, f))
        if (len({r["prompt_id"] for r in text_cases}) != len(text_cases)
                or len(text_cases) != 160 or not all(r["prompt"] and r["text"] for r in text_cases)):
            raise ValueError("LongText-Bench prompt mismatch")
    base = ROOT / "eval/ImgEdit/Benchmark/Basic"
    edits = json.loads((base / "basic_edit.json").read_text())
    templates = json.loads((base / "prompts.json").read_text())
    if len(edits) != 737 or {r["edit_type"] for r in edits.values()} != set(templates):
        raise ValueError("ImgEdit edit type mismatch")
    print(f"LongText-Bench: 160 EN, 160 ZH. ImgEdit: {len(edits)} edits, {len(templates)} types.")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    geneval_plus()
    geneval2()
    other_benchmarks()
