"""Extra control: keep Color's complete prompt and remove just the guidance pixels."""
from pair_api import HERE,cases,post
from pathlib import Path
import shutil,base64,time,json
from PIL import Image
for i,c in enumerate(cases,1):
    id=c['id']
    parent=HERE/'results/color'/id
    target=HERE/'results/formatted'/id
    target.mkdir(parents=True,exist_ok=True)
    for _ in range(120):
        if (parent/'metrics.json').exists():
            meta=json.loads((parent/'metrics.json').read_text())
            if meta['status']=='ok':
                break
            if meta['status']=='failed':
                raise RuntimeError(id)
        time.sleep(4)
    else: raise TimeoutError(id)
    p=meta['i2i_prompt']
    assert meta['seed']==42
    d=post(28975,'/render',dict(id='r%02d'%i,prompt=p,seed=42,image=None))
    plain=target/'plain.png'
    plain.write_bytes(base64.b64decode(d['image']))
    with Image.open(plain) as img:
        assert img.size==(1024,1024)
        img.verify()
    shutil.copyfile(parent/'final.png',target/'final.png')
    (target/'flux_plain.json').write_text(json.dumps(d['metrics'],indent=2))
    print(id,d['metrics']['seconds'],flush=True)
