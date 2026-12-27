"""CPU-only I/O helpers. Prefetch weights for the next blocks and cache exact forward results."""
import hashlib, json, struct
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from safetensors.torch import load_file, save_file

def read_range(path, start, end):
    with open(path,'rb') as f:
        f.seek(start)
        while f.tell()<end and f.read(min(2**20,end-f.tell())): pass

def offsets(folder):
    files={}
    for path in folder.glob('*.safetensors'):
        with path.open('rb') as f:
            size=struct.unpack('<Q',f.read(8))[0]
            header=json.loads(f.read(size))
        for key,val in header.items():
            if 'data_offsets' in val:
                a,b=val['data_offsets']
                files[key]=(path,8+size+a,8+size+b)
    return files

def ahead(model,folder,blocks):
    files=offsets(folder)
    items=[]
    for name,mod in model.named_modules():
        if name not in blocks: continue
        by_file={}
        for key in mod.state_dict():
            if name+'.'+key not in files: continue
            p,a,b=files[name+'.'+key]
            by_file.setdefault(p,[]).extend((a,b))
        items.append((mod,[(p,min(ends),max(ends)) for p,ends in by_file.items()]))
    pool=ThreadPoolExecutor(4)
    future={}
    def prepare(i):
        def hook(*args):
            for j in range(i,min(i+5,len(items))):
                if j not in future:
                    future[j]=[pool.submit(read_range,*r) for r in items[j][1]]
            for f in future.pop(i): f.result()
        return hook
    for i,(mod,_) in enumerate(items): mod.register_forward_pre_hook(prepare(i))

def prepare(pipeline,repo,cache):
    cache.mkdir(exist_ok=True,parents=True)
    ahead(pipeline.text_encoder,repo/'text_encoder',{f'model.layers.{i}' for i in range(36)})
    blocks={f'transformer_blocks.{i}' for i in range(5)}|{f'single_transformer_blocks.{i}' for i in range(20)}
    ahead(pipeline.transformer,repo/'transformer',blocks)
    def wrap(name,fn):
        def run(*args,**kw):
            import torch
            h=hashlib.sha256()
            for k,v in enumerate(args+tuple(sorted(kw.items()))):
                x=v[1] if isinstance(v,tuple) and len(v)==2 else v
                if isinstance(x,torch.Tensor):
                    h.update(str((x.shape,x.dtype)).encode())
                    h.update(x.detach().cpu().contiguous().view(torch.uint8).numpy().tobytes())
                else: h.update(str(v).encode())
            output=cache/(name+'-'+h.hexdigest()+'.safetensors')
            if output.exists():
                print('reusing',output.name,flush=True)
                vals=load_file(str(output))
                return tuple(vals[str(i)] for i in range(len(vals)))
            result=fn(*args,**kw)
            assert isinstance(result,tuple)
            temp=output.with_suffix('.tmp')
            save_file({str(i):t.contiguous() for i,t in enumerate(result)},str(temp))
            temp.replace(output)
            return result
        return run
    pipeline.encode_prompt=wrap('text',pipeline.encode_prompt)
    pipeline.transformer.forward=wrap('noise',pipeline.transformer.forward)
