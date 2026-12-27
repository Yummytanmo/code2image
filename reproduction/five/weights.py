"""Measure stored tensor data without loading the models or assuming a particular device."""
import collections, json, os, struct
from pathlib import Path
root = Path(os.getenv("FIVE_MODELS","/data/cache/code2image-five"))
paths = [root/"FLUX.2-klein-4B", root/"LongCat-Image", Path(os.getenv("FIVE_QWEN","/data/models/Qwen3-VL-8B-Instruct"))]
results={}
for model in paths:
    groups=collections.defaultdict(collections.Counter)
    files=list(model.rglob('*.safetensors'))
    assert files,model
    for p in sorted(files):
        with p.open('rb') as stream:
            n=struct.unpack('<Q',stream.read(8))[0]
            assert n<150_000_000
            header=json.loads(stream.read(n))
        for k,entry in header.items():
            if k=='__metadata__': continue
            start,end=entry['data_offsets']
            groups[p.parent.name][entry['dtype']]+=end-start
    size=sum(sum(c.values()) for c in groups.values())
    results[model.name]=dict(nfiles=len(files),tensor_GiB=round(size/2**30,3),tensor_bytes=size,component_bytes=groups)
    print(model.name,results[model.name]['tensor_GiB'],'GiB')
Path(__file__).with_name('tensor_sizes.json').write_text(json.dumps(results,indent=2)+'\n')
