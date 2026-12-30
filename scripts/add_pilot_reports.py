"""Build two independent static studies. Publish only reviewed records and their referenced assets."""
import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_STORED

from PIL import Image

ROOT = Path(__file__).resolve().parents[1] / 'visual-pilot'
STATIC = {'index.html', 'style.css', 'app.js', 'data.js', 'mark.svg'}
CSV = {2: {'votes', 'effects', 'details', 'summary', 'matching'},
       3: {'votes', 'effects', 'summary', 'edges', 'pairs'}}
ARMS = {2: 'C SF MF SM GW GS LY TP BP BF TXT D2 DP DF'.split(),
        3: 'FULL GEO PHY SEL ROI ADP EDIT REF'.split()}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load_report(number):
    folder = ROOT / f'round{number}'
    js = (folder/'data.js').read_text(encoding='utf8').strip()
    prefix = f'const round{number} = '
    require(js.startswith(prefix) and js.endswith(';'), 'Unexpected data wrapper')
    return json.loads(js[len(prefix):-1])


def verify(record, width):
    votes = record['judges']
    require(len(votes) == 3, 'Three AI reviews expected')
    for vote in votes:
        require(len(vote['scores']) == width and all(type(v) is int and v in (0, 1) for v in vote['scores']), 'Invalid vote')
        require(vote['note'].strip() and not re.search(r'[<>]|https?://',vote['note']), 'Unexpected note')
    require(record['scores'] == [int(sum(values) >= 2) for values in zip(*(v['scores'] for v in votes))],
            'Majority and votes differ')


def report(number, target):
    folder = ROOT / f'round{number}'
    data = load_report(number)
    cases = set(itertools.product(['V01','V02','V03','V04'], [42,137], ARMS[number]))
    if number == 2:
        cases.update(itertools.product(['V01','V02','V03','V04'], [0], ['direct-BP','direct-BF']))
    assets = set()
    for row in data['trials']:
        key = row['scene'], row['seed'], row['arm']
        require(key in cases, f'Duplicate or unknown trial {key}')
        cases.remove(key)
        require(all(math.isfinite(row[k]) and row[k] >= 0 for k in ('elapsed','guideTime')), 'Unexpected timing')
        for name in ('image', 'guide', 'aux'):
            path = row.get(name)
            if path is not None:
                require(re.fullmatch(r'(?:images|guides)/V0[1-4]-[A-Za-z0-9-]+\.png', path) and path.startswith(('images/'+key[0], 'guides/'+key[0])), 'Unrecognized file name')
                assets.add(path)
        verify(row['quality'], 4 if number == 2 else 6)
        if number == 2 and key[2] in ('TXT','D2','DP','DF','BP','BF'):
            verify(row['detail'],2)
        if number == 3:
            require(row['image'] == 'images/%s-%s-%s.png'%key, 'Bad mapping')
            require(row['sha256'] == hashlib.sha256((folder/row['image']).read_bytes()).hexdigest(), 'Changed image')
            require((row['arm'] == 'REF') == bool(row['aux']), 'Wrong secondary input')
            if row['arm'] == 'FULL':
                df = ROOT/'round2'/('images/%s-%s-DF.png'%key[:2])
                require((folder/row['image']).read_bytes() == df.read_bytes(), 'Baseline no longer matches round 2')
    require(not cases and len(assets) == (148 if number == 2 else 96), f'Missing trials or images in {folder.name}')
    for name in sorted(assets):
        with Image.open(folder/name) as im:
            require(im.format == 'PNG' and im.size == (1024,1024) and im.mode == 'RGB' and not im.info, name)
            im.load()
            # Only the web gallery uses thumbnails. Full-resolution PNGs stay in the viewer and ZIP.
            preview = (target/'preview'/name).with_suffix('.webp')
            preview.parent.mkdir(parents=True, exist_ok=True)
            im.thumbnail((640,640), Image.Resampling.LANCZOS)
            im.save(preview, format='WEBP',quality=90,method=4)
            with Image.open(preview) as check:
                require(check.size == (640,640) and check.format == 'WEBP', 'Bad thumbnail')
    files = STATIC | assets | {f'{name}.csv' for name in CSV[number]}
    with (folder/'votes.csv').open(encoding='utf-8-sig') as file:
        require(len(list(csv.DictReader(file))) == (504 if number==2 else 192), 'Incorrect vote count')
    if number == 3:
        with (folder/'pairs.csv').open(encoding='utf-8-sig') as f:
            comparisons = list(csv.DictReader(f))
        require(len(comparisons) == 16, 'Missing realism votes')
        for r in comparisons:
            votes = [r[k] for k in 'abc']
            verdict = 'win' if votes.count(r['side'])>=2 else 'loss' if votes.count('AB'.replace(r['side'],''))>=2 else 'tie'
            require(verdict == r['verdict'], 'Incorrect pair annotation')
        with (folder/'edges.csv').open(encoding='utf-8-sig') as f:
            edges = list(csv.DictReader(f))
        require(len(edges) == 64 and all(0 <= float(v) <= 1 for r in edges for k,v in r.items() if k.startswith('vs_')), 'Bad edge scores')
    target.mkdir(parents=True,exist_ok=True)
    with ZipFile(target/'download.zip', 'w', compression=ZIP_STORED) as bundle:
        for name in sorted(files):
            src = folder/name
            require(src.is_file() and src.resolve() == src, f'Invalid source {name}')
            if name not in assets:
                content = src.read_text(encoding='utf-8-sig')
                require(not re.search(r'(?i)/home/|/data/wang|github_pat_|gh[pousr]_|sk-[a-z0-9]{15,}|api[_-]?key\s*[:=]|private key-----', content), 'Unexpected text in '+name)
            dest = target/name
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(src,dest)
            bundle.write(src,name)
    print(f'Round {number}: {len(assets)} verified PNGs, {len(data["trials"])} records, offline ZIP')


def build(target):
    with TemporaryDirectory(dir=target.parent) as tmp:
        root = Path(tmp)
        for number in [2,3]:
            report(number,root/f'round{number}')
        for sub in root.iterdir():
            for item in (target/sub.name).rglob('*'):
                require(not item.is_symlink() and (root/item.relative_to(target)).exists(), 'Stale publication file')
            shutil.copytree(sub,target/sub.name,dirs_exist_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=ROOT.parent/'_site'/'visual-pilot')
    build(parser.parse_args().out)
