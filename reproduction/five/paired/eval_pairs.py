"""Blind the paired pilot images, then score annotated sheets. Requires Pillow."""
import argparse
import csv
import hashlib
import json
import random
import string
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "eval/Echo-4o/test_scripts/Geneval++.jsonl"
PROMPTS = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text())}
METHODS = ("cap", "genclaw", "color", "formatted")
VARIANTS = ("plain", "final")


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def pixels(path):
    with Image.open(path) as im:
        return im.convert("RGB")


def digest(im):
    return hashlib.sha256(str(im.size).encode() + im.tobytes()).hexdigest()


def render(out, case, pictures, side, full):
    # No cropping or image-specific scaling. A separate high-res review is optional.
    gap = 8
    sheet = Image.new("RGB", ((side + gap) * len(pictures) + gap, side + 85), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("DejaVuSans.ttf", 18)
    draw.text((gap, 8), f"{case['id']}   {case['prompt']}", font=font, fill="black")
    for j, im in enumerate(pictures):
        x = gap + j * (side + gap)
        slot = string.ascii_uppercase[j]
        draw.text((x + side / 2, 51), slot, anchor="mm", font=font, fill="black")
        sheet.paste(ImageOps.pad(im, (side, side), method=Image.Resampling.LANCZOS, color="#eeeeee"), (x, 75))
        if full:
            im.save(out / f"{case['id']}_{slot}.png")
    sheet.save(out / f"{case['id']}.jpg", quality=96, subsampling=0)


def blind(args):
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    key = load(out / "key.json", {})
    ratings = load(out / "ratings.json", {})
    ids = args.ids.split(",") if args.ids else list(PROMPTS)
    methods = args.methods.split(",")
    if len(set(methods)) != len(methods) or not set(methods) <= set(METHODS):
        raise ValueError("Select cap, genclaw, color, formatted or a comma-separated combination")
    raw = [json.loads(s) for s in SOURCE.read_text().splitlines()]
    if not set(ids) <= PROMPTS.keys():
        raise ValueError(f"Unknown IDs: {set(ids) - PROMPTS.keys()}")
    for cid in ids:
        case = PROMPTS[cid]
        if {k: v for k, v in case.items() if k not in ("id", "original_id")} != raw[case["original_id"] - 1]:
            raise ValueError(f"{cid} differs from source row {case['original_id']}")
        slots = []
        images = {}
        for method in methods:
            for variant in VARIANTS:
                rel = f"{method}/{cid}/{variant}.png"
                if (args.results / rel).is_file():
                    images[rel] = pixels(args.results / rel)
                    slots.append(dict(method=method, variant=variant, path=rel, sha256=digest(images[rel])))
        if len(slots) != len(methods) * 2:
            print(f"Skipped {cid}, incomplete image set ({len(slots)}/{len(methods)*2})")
            continue
        if cid in key:
            if {s["path"]: s for s in slots} != {s["path"]: s for s in key[cid]}:
                raise ValueError(f"{cid}: method or image changed. Use a fresh --out directory.")
            slots = key[cid]
        else:
            random.SystemRandom().shuffle(slots)
        key[cid] = slots
        ratings.setdefault(cid, [""] * len(slots))
        render(out, case, [images[s["path"]] for s in slots], args.side, args.full)
        print(out / f"{cid}.jpg")
    if not key:
        raise ValueError("No complete cases")
    dump(out / "key.json", key)
    dump(out / "ratings.json", ratings)


def annotate(case, rating):
    # Optional note follows a hash. Leave a missing class as zero, never omit a field.
    fields, _, note = rating.partition("#")
    fields = [int(s) for s in fields.split()]
    target = [e["count"] for e in case["include"]]
    spatial = case["tag"] == "spatial_count_attr"
    counts, flags = fields[:len(target)], fields[len(target):]
    if (len(flags) != 1 + int(spatial) or not set(flags) <= {0, 1}
            or min(counts) < 0 or (spatial and flags[0] and 0 in counts)):
        raise ValueError(f"{case['id']}: invalid observation {rating!r}")
    exact = int(counts == target)
    position = flags[0] if spatial else None
    joint = int(exact and (not spatial or position))
    return dict(counts=counts, count=exact, position=position, joint=joint,
                photo=flags[-1], strict=int(joint and flags[-1]), note=note.strip())


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def score(args):
    out = args.out
    key, ratings = load(out / "key.json", {}), load(out / "ratings.json", {})
    ids = args.ids.split(",") if args.ids else list(key)
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= key.keys():
        raise ValueError("Choose distinct IDs in key.json after running blind")
    detail, duplicated = [], {}
    for cid in ids:
        case = PROMPTS[cid]
        if len(ratings.get(cid, [])) != len(key[cid]):
            raise ValueError(f"{cid} has missing ratings")
        for i, (slot, rating) in enumerate(zip(key[cid], ratings[cid])):
            label = string.ascii_uppercase[i]
            if not rating:
                raise ValueError(f"{cid} {label} missing rating")
            if digest(pixels(args.results / slot["path"])) != slot["sha256"]:
                raise ValueError(f"{cid} {label} image changed since blinding")
            obs = annotate(case, rating)
            ident = (cid, slot["sha256"])
            facts = {k: v for k, v in obs.items() if k != "note"}
            if ident in duplicated and facts != duplicated[ident][1]:
                raise ValueError(f"{cid} {label} and {duplicated[ident][0]} are identical but rated differently")
            duplicated[ident] = (label, facts)
            detail.append(dict(id=cid, original_id=case["original_id"], slot=label, **slot, **obs))
    index = {(r["id"], r["method"], r["variant"]): r for r in detail}
    summary = []
    for method in METHODS:
        for group, metric in (("all", "count"), ("counting", "count"),
                              ("spatial_count_attr", "count"), ("spatial_count_attr", "position"),
                              ("spatial_count_attr", "joint"), ("all", "joint"), ("all", "photo"),
                              ("all", "strict")):
            pairs = {}
            for cid in ids:
                if group != "all" and PROMPTS[cid]["tag"] != group:
                    continue
                if (cid, method, "plain") in index:
                    pairs[cid] = tuple(index[cid, method, v][metric] for v in VARIANTS)
            n = len(pairs)
            if not n:
                continue
            plain, final = map(sum, zip(*pairs.values()))
            wins = [c for c, val in pairs.items() if val == (0, 1)]
            losses = [c for c, val in pairs.items() if val == (1, 0)]
            summary.append(dict(method=method, group=group, metric=metric, n=n, plain=plain, final=final,
                                plain_pct=round(plain*100/n, 2), final_pct=round(final*100/n, 2),
                                delta_pp=round((final-plain)*100/n, 2), wins=len(wins),
                                ties=n-len(wins)-len(losses), losses=len(losses),
                                improved=" ".join(wins), regressed=" ".join(losses)))
            print(f"{method:9} {group:18} {metric:9} {plain}/{n} -> {final}/{n}  {(final-plain)*100/n:+.2f} pp")
    write_csv(out / "details.csv", detail)
    write_csv(out / "summary.csv", summary)
    dump(out / "scores.json", dict(summary=summary, details=detail))


if __name__ == "__main__":
    pars = argparse.ArgumentParser(description=__doc__)
    pars.add_argument("action", choices=("blind", "score"))
    pars.add_argument("--ids", help="comma-separated case IDs. Default: all available")
    pars.add_argument("--methods", default="cap,genclaw", help="methods to blind (default cap,genclaw)")
    pars.add_argument("--results", type=Path, default=HERE / "results")
    pars.add_argument("--out", type=Path, default=HERE / "blind")
    pars.add_argument("--side", type=int, default=384, help="thumbnail edge length")
    pars.add_argument("--full", action="store_true", help="also export full-size anonymized PNGs")
    args = pars.parse_args()
    (blind if args.action == "blind" else score)(args)
