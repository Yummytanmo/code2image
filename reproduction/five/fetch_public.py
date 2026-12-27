"""Download only the diffusers layout. Save outside this checkout if desired."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib, json, os, sys, time, urllib.request
from pathlib import Path


repos = {"msflux": "black-forest-labs/FLUX.2-klein-4B", "longcat":"meituan-longcat/LongCat-Image"}
root=Path(sys.argv[1])
def get_url(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "modelscope/1.31.0", "Accept-Encoding": "identity"}),timeout=95)
def get_file(row):
    repo,path,size,sha = row
    dest=root/repo.split('/')[1]/path
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix(dest.suffix+'.part')
    if dest.exists() and dest.stat().st_size==size and hashlib.file_digest(dest.open('rb'),'sha256').hexdigest()==sha:
        print('cached',path,flush=True)
        return
    for attempt in range(3):
        try:
            t=time.monotonic()
            hasher=hashlib.sha256()
            with get_url(f'https://modelscope.cn/api/v1/models/{repo}/repo?Revision=master&FilePath={path}') as f, tmp.open('wb') as out:
                while data:=f.read(2**20):
                    out.write(data)
                    hasher.update(data)
            if tmp.stat().st_size!=size or hasher.hexdigest()!=sha: raise ValueError(f'bad size or sha256 ({tmp.stat().st_size} bytes)')
            tmp.replace(dest)
            print('ok',repo,path,size,round(time.monotonic()-t,1),flush=True)
            return
        except Exception as e:
            print('retry',repo,path,type(e).__name__,getattr(e,'code',None), str(e)[:80] if isinstance(e,ValueError) else '',flush=True)
            time.sleep(3+attempt*4)
    raise RuntimeError(path)
rows=[]
for key in sys.argv[2:] or repos:
    repo=repos[key]
    name=repo.split('/')[1]
    manifest=root/(name+'.json')
    root.mkdir(exist_ok=True,parents=True)
    if not manifest.exists():
        with get_url(f'https://modelscope.cn/api/v1/models/{repo}/repo/files?Recursive=true') as f: raw=json.load(f)
        manifest.write_text(json.dumps(raw))
    for row in json.loads(manifest.read_text())['Data']['Files']:
        path=row['Path']
        if row['Type']!='blob' or (path not in ('model_index.json','LICENSE.md','README.md') and path.split('/')[0] not in ('scheduler','text_encoder','tokenizer','transformer','vae','text_processor')): continue
        assert '..' not in Path(path).parts and not Path(path).is_absolute() and len(row['Sha256'])==64
        rows.append((repo,path,row['Size'],row['Sha256']))
print('total bytes',sum(r[2] for r in rows),flush=True)
failed=[]
with ThreadPoolExecutor(5) as pool:
    tasks={pool.submit(get_file,r):r for r in rows}
    for fut in as_completed(tasks):
        if fut.exception(): failed.append(tasks[fut][:2])
print('failed',failed)
sys.exit(1 if failed else 0)
