"""One authenticated FLUX.2 service shared by the direct and GenClaw arms on GPU 5."""
import base64, hashlib, hmac, io, json, os, re, time, traceback, threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from PIL import Image
import torch
from diffusers import Flux2KleinPipeline
os.umask(0o077)
AUTH='Bearer '+os.environ.pop('PAIR_TOKEN')
assert len(AUTH)>30 and os.environ['CUDA_VISIBLE_DEVICES']=='5' and torch.cuda.device_count()==1
GIB=1024**3
torch.cuda.set_per_process_memory_fraction(40*GIB/torch.cuda.get_device_properties(0).total_memory)
assert torch.cuda.mem_get_info()[0] > 47*GIB
lock=threading.Lock()
pipe=Flux2KleinPipeline.from_pretrained(os.path.join(os.environ['FIVE_MODELS'],'FLUX.2-klein-4B'),dtype=torch.bfloat16,local_files_only=True).to('cuda')
pipe.set_progress_bar_config(disable=True)
root=Path(__file__).resolve().parent/'results'/'flux'
def render(d):
    key,prompt,seed=d['id'],d['prompt'],d['seed']
    if not re.fullmatch(r'[a-z][0-9]{2}',key) or not (0<len(prompt)<10000 and 0<=seed<2**32):
        raise ValueError('invalid parameters')
    data=base64.b64decode(d.get('image') or '',validate=True)
    mode='guided' if data else 'plain'
    ref=Image.open(io.BytesIO(data)).convert('RGB') if data else None
    path=root/key; path.mkdir(exist_ok=True,parents=True)
    stats=path/(mode+'.json'); file=path/(mode+'.png')
    inputs=dict(id=key,seed=seed,prompt=prompt,image_sha256=hashlib.sha256(data).hexdigest() if data else None)
    if file.exists() and stats.exists() and json.loads(stats.read_text())['input']==inputs:
        m=json.loads(stats.read_text())
    else:
        torch.cuda.empty_cache()
        if torch.cuda.mem_get_info()[0]+torch.cuda.memory_reserved()<47*GIB:
            raise RuntimeError('Insufficient headroom')
        t=time.monotonic(); torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode():
            out=pipe(prompt=prompt,image=[ref] if ref else None,height=1024,width=1024,num_inference_steps=4,
                 guidance_scale=1.0,generator=torch.Generator('cuda').manual_seed(seed)).images[0]
        torch.cuda.synchronize()
        m=dict(input=inputs,model='FLUX.2-klein-4B',gpu=5,steps=4,shape=[1024,1024],guidance=1.0,
               seconds=round(time.monotonic()-t,3),peak_GiB=round(torch.cuda.max_memory_allocated()/GIB,3),
               reserved_GiB=round(torch.cuda.max_memory_reserved()/GIB,3))
        out.save(file); stats.write_text(json.dumps(m,indent=2))
    print(key,mode,m['seconds'],flush=True)
    return {'ok':True,'metrics':m,'image':base64.b64encode(file.read_bytes()).decode()}
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,code,d):
        body=json.dumps(d).encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def do_GET(self):
        if self.path=='/health': self.reply(200,dict(ok=True,gpu=5,busy=lock.locked(),model='FLUX.2-klein-4B'))
        else: self.reply(404,{})
    def do_POST(self):
        if self.path!='/render' or not hmac.compare_digest(self.headers.get('Authorization',''),AUTH):
            return self.reply(403,{})
        n=int(self.headers.get('Content-Length',0))
        if not 1<=n<=12*1024**2: return self.reply(400,{})
        self.connection.settimeout(50)
        try:
            d=json.loads(self.rfile.read(n))
            with lock: info=render(d)
        except Exception as e:
            traceback.print_tb(e.__traceback__)
            return self.reply(500,{'error':type(e).__name__})
        self.reply(200,info)
with ThreadingHTTPServer(('127.0.0.1',int(os.environ['PAIR_PORT'])),Handler) as http:
    print('READY FLUX',flush=True)
    http.serve_forever()
