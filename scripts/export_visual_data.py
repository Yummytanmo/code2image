"""Export only the public result fields and original PNGs from the local pilot.

Run once from a checkout containing the raw trial logs. Pages consumes the
checked-in data directory directly and never needs access to private logs.
"""
import csv
import hashlib
import itertools
import json
import math
import re
import statistics
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/visual-computation-pilot/mini'
RUN = SOURCE / 'run'
OUT = ROOT / 'visual-pilot/data'
SCENES = ('V01', 'V02', 'V03', 'V04')
SEEDS = (42, 137)
ARMS = ('B', 'S', 'M', 'SM', 'C', 'GS')
FIELDS = ('layout', 'shadow', 'mirror', 'photo')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def keyed(path):
    items = rows(path)
    out = {(r['family_id'], int(r['seed']), r['condition']): r for r in items}
    require(len(items) == len(out) and set(out) == set(itertools.product(SCENES, SEEDS, ARMS)),
            f'Missing or duplicate conditions in {path.name}')
    return out


def text(s):
    # The question and the three judges' comments are the only free text fields.
    require(s and s.isprintable() and s.lstrip()[0] not in '=+-@' and not re.search(
        r'[<>@/\\]|https?:|gh[pousr]_|github_pat_|sk-[a-zA-Z0-9]{12,}', s),
        'Unexpected path, markup, identifier or link in text')
    return s


def image(path):
    require(path.is_file() and not path.is_symlink(), f'Missing image {path.name}')
    with Image.open(path) as img:
        require(img.format == 'PNG' and img.size == (1024, 1024) and img.mode == 'RGB'
                and not img.info, f'Unexpected image properties or metadata in {path.name}')
        img.load()
        require(not img.info, f'Unexpected metadata in {path.name}')
    return path.read_bytes()


def export():
    votes = keyed(RUN / 'dev-votes.csv')
    plan = keyed(SOURCE / 'prepared/dev_plan.csv')
    forms = {}
    for part in ('part1', 'part2'):
        for name in ('questions', 'a', 'b', 'c'):
            data = rows(RUN / f'blind-{part}/{name}.csv')
            by_id = {r['id']: r for r in data}
            require(len(by_id) == len(data) == 24, 'Incomplete review form')
            forms[part, name] = by_id

    records, assets, seen = [], {}, set()
    for key in itertools.product(SCENES, SEEDS, ARMS):
        scene, seed, arm = key
        r, p = votes[key], plan[key]
        sample, part, idx = r['sample'], r['part'], r['id']
        stage = int(p['stage'])
        require(stage in (1, 2, 3) and re.fullmatch(r'[0-9a-f]{14}', sample), 'Invalid trial')
        require((part, idx) not in seen, 'Duplicate anonymous trial')
        seen.add((part, idx))
        prompt = text(p['prompt'])
        require(prompt == forms[part, 'questions'][idx]['prompt'], 'Prompt mismatch')
        judges = []
        for name in 'abc':
            review = forms[part, name][idx]
            require(re.fullmatch('[01]{4}', r[name]) and r[name] == review['score'],
                    'Rating mismatch')
            judges.append(dict(scores=list(map(int, r[name])), note=text(review['note'])))
        scores = [int(sum(col) >= 2) for col in zip(*(j['scores'] for j in judges))]
        require(''.join(map(str, scores)) == r['vote'], 'Incorrect majority rating')
        elapsed, guide_s = float(r['elapsed_s']), float(r['guide_s'])
        require(0 < guide_s < elapsed <= 30, 'Unexpected time')
        img = image(RUN / f'stage-{stage}/images/{sample}.png')
        digest = hashlib.sha256(img).hexdigest()
        require(digest == r['sha256'], f'Hash mismatch at {key}')
        photo, guide = f'images/{scene}-{seed}-{arm}.png', f'guides/{scene}-{arm}.png'
        assets[photo] = img
        require(p['guide'] == Path(guide).name, 'Guide mismatch')
        if guide not in assets:
            assets[guide] = image(SOURCE / 'prepared' / Path(guide).name)
        records.append(dict(scene=scene, seed=seed, arm=arm, prompt=prompt,
                            image='data/' + photo, guide='data/' + guide,
                            elapsed=elapsed, guideTime=guide_s, scores=scores,
                            judges=judges, sha256=digest))
    require(len({r['sha256'] for r in records}) == 48, 'Duplicate image')

    summary = rows(RUN / 'dev-summary.csv')
    header = ['condition', 'n', *FIELDS, 'mean', 'all_pass', 'median_s']
    require([r['condition'] for r in summary] == [*ARMS, 'Total'], 'Unexpected summary')
    for r in summary:
        group = [x for x in records if r['condition'] in ('Total', x['arm'])]
        counts = [sum(col) for col in zip(*(x['scores'] for x in group))]
        expected = [len(group), *counts, sum(counts)/(len(group)*4),
                    sum(all(x['scores']) for x in group),
                    round(statistics.median(x['elapsed'] for x in group), 4)]
        require(expected == [float(r[k]) for k in header[1:]], 'Summary mismatch')

    raw = json.loads((SOURCE / 'prepared/timing.json').read_text())
    names = ['repetitions', 'mesh_ms', 'once_ms', 'twice_ms', 'saved_ms', 'q25_ms', 'q75_ms']
    require(tuple(row['scene'] for row in raw) == SCENES, 'Unexpected CPU scenes')
    require(all(math.isfinite(r[k]) for r in raw for k in names), 'Invalid CPU measurements')
    timing = [{k: row[k] for k in ('scene', *names)} for row in raw]

    for path, content in assets.items():
        file = OUT / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)
    for name, obj in [('records', records), ('timing', timing)]:
        (OUT / f'{name}.json').write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n',
                                          encoding='utf-8')
    with (OUT / 'summary.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=header, extrasaction='ignore', lineterminator='\n')
        writer.writeheader()
        writer.writerows(summary)
    with (OUT / 'records.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['scene', 'seed', 'arm', *FIELDS, 'mean', 'all_pass', 'elapsed_s',
                         'guide_s', 'image', 'guide', 'sha256', 'prompt',
                         *(f'{j}_{k}' for j in 'abc' for k in (*FIELDS, 'note'))])
        for item in records:
            scores = item['scores']
            writer.writerow([item['scene'], item['seed'], item['arm'], *scores,
                             sum(scores)/4, int(all(scores)), item['elapsed'], item['guideTime'],
                             item['image'], item['guide'], item['sha256'], item['prompt'],
                             *(v for j in item['judges'] for v in (*j['scores'], j['note']))])
    print(f'Validated and exported {len(records)} records, {len(assets)} PNGs to {OUT.name}/')


if __name__ == '__main__':
    export()
