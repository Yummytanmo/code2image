"""REVERIX stays on the development host. Images and decisions cross an SSH tunnel."""
import os,json,time,base64,io,http.client,hmac,threading,traceback
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from PIL import Image
import requests
HERE=Path(__file__).resolve().parent
STATE=HERE.parents[1]/'.runtime/five/paired'
AUTH='Bearer '+(STATE/'token').read_text().strip()
MODEL='gpt-6.2-sol'
BASE=os.getenv('REVERIX_BASE_URL') or (STATE/'base_url').read_text().strip()
ENDPOINT=BASE.rstrip('/')+'/responses'
cases=json.loads((HERE/'cases.json').read_text())
allowed={x['id']:x['prompt'] for x in cases}

def post(port,path,payload,timeout=360):
    sock=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout)
    try:
        sock.request('POST',path,json.dumps(payload).encode(),{'Authorization':AUTH,'Content-Type':'application/json'})
        r=sock.getresponse()
        data=json.loads(r.read())
        if r.status!=200: raise RuntimeError((r.status,data.get('error','failed')))
        return data
    finally: sock.close()

def encode(im):
    f=io.BytesIO()
    im.convert('RGB').save(f,'PNG')
    return base64.b64encode(f.getvalue()).decode()
def render_flux(id,prompt,image,seed):
    d=post(28975,'/render',dict(id=id,prompt=prompt,seed=seed,image=encode(image) if image else None))
    folder=HERE/'results/genclaw'/id
    (folder/('flux_guided.json' if image else 'flux_plain.json')).write_text(json.dumps(d['metrics'],indent=2))
    return Image.open(io.BytesIO(base64.b64decode(d['image']))).convert('RGB')

def render_color(id,prompt,image,seed):
    # Separate GPU cache from the unmodified-prompt ablation.
    cache_id='r%02d'%([c['id'] for c in cases].index(id)+1)
    d=post(28975,'/render',dict(id=cache_id,prompt=prompt,seed=seed,image=encode(image)))
    folder=HERE/'results/color'/id
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'flux_color.json').write_text(json.dumps(d['metrics'],indent=2))
    return Image.open(io.BytesIO(base64.b64decode(d['image']))).convert('RGB')

def log(info):
    with (HERE/'usage.jsonl').open('a') as f:
        f.write(json.dumps(info,ensure_ascii=False)+'\n')
def responses(prompt,images,model,limit,schema=None,tag='genclaw'):
    assert model==MODEL
    content=[dict(type='input_text',text=prompt)]+[dict(type='input_image',image_url='data:image/png;base64,'+s,detail='high') for s in images]
    body=dict(model=model,input=[dict(role='user',content=content)],store=False,
              max_output_tokens=limit,reasoning=dict(effort='medium' if schema else 'low'))
    if schema:
        body['text']=dict(format=dict(type='json_schema',name='t2i_controller',schema=schema,strict=True))
    headers={'Authorization':'Bearer '+os.environ['REVERIX_API_KEY']}
    for trial in range(3):
        start=time.monotonic()
        try:
            resp=requests.post(ENDPOINT,json=body,headers=headers,timeout=(15,220),allow_redirects=False)
        except requests.RequestException as exc:
            print(tag,'request failed',type(exc).__name__,flush=True)
            if trial==2: raise RuntimeError('transport failure') from None
            time.sleep(3+trial*6)
            continue
        info=dict(tag=tag,model=model,http=resp.status_code,images=len(images),elapsed=round(time.monotonic()-start,2))
        if resp.status_code!=200:
            log(info)
            print(tag,'API status',resp.status_code,resp.text[:200].replace(os.environ['REVERIX_API_KEY'],'***'),flush=True)
            if resp.status_code in [429,500,502,503,504] and trial<2:
                time.sleep(6*(trial+1));continue
            raise RuntimeError(f'REVERIX HTTP {resp.status_code}')
        obj=resp.json()
        info.update(served=obj.get('model'),status=obj.get('status'),usage=obj.get('usage'))
        log(info)
        answer=''.join(c.get('text','') for row in obj.get('output',[]) for c in row.get('content',[]) if c.get('type')=='output_text')
        if not answer or obj.get('status')=='incomplete':
            print(tag,'incomplete',obj.get('incomplete_details'),flush=True)
            raise ValueError('incomplete model response')
        return answer
def chat(prompt,images,model,max_tokens=4096):
    return responses(prompt,[encode(i) for i in images],model,max(max_tokens*2,3000),tag=os.environ.get('PAIR_ARM','genclaw')+'/'+os.environ.get('PAIR_CASE',''))
class Callback(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,status,obj):
        data=json.dumps(obj).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(data)))
        self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        if self.path!='/vlm' or not hmac.compare_digest(self.headers.get('Authorization',''),AUTH): return self.reply(403,{})
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<18*1024**2: return self.reply(400,{})
        try:
            req=json.loads(self.rfile.read(n)); key=req['id']
            if key not in allowed or len(req['images'])>6: return self.reply(400,{})
            folder=HERE/'results/decisions'/key
            folder.mkdir(exist_ok=True,parents=True)
            print('review',key,len(req['images']),flush=True)
            answer=responses(req['task'],req['images'],MODEL,12000,schema=req['schema'],tag='cap/'+key)
            d=json.loads(answer)
            (folder/f'{time.time_ns()}.json').write_text(json.dumps(dict(task=req['task'],output=d),ensure_ascii=False,indent=2))
            print(key,d.get('action','FIX'),flush=True)
        except Exception as e:
            print('callback failed',type(e).__name__,flush=True)
            traceback.print_tb(e.__traceback__)
            return self.reply(502,{})
        self.reply(200,d)
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',28976),Callback) as server:
        print('REVERIX callback ready',flush=True)
        server.serve_forever()
