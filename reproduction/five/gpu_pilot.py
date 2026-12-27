"""Single GPU, sequential inference. No external API and no upstream edits."""
import os, sys, time, contextlib, gc, io, base64, json, re, traceback, importlib.metadata as md
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT/'hybrid/AutoRef'), str(ROOT/'agents/code_as_pixels/src')]
MODEL_ROOT=Path(os.getenv('FIVE_MODELS','/data/cache/code2image-five'))
QWEN=Path(os.getenv('FIVE_QWEN','/data/models/Qwen3-VL-8B-Instruct'))
os.environ['AUTOREF_OUTPUTS']=str(ROOT/'.runtime/five/autoref')
from autoref.generators import get_generator, release
from autoref.harness import Context,load_harness
GEN=get_generator("flux-klein-4b")
GEN.repo=str(MODEL_ROOT/'FLUX.2-klein-4B')
REFS=[str(ROOT/'results/hybrid'/p) for p in ('genevalpp-41.png','tea.png')]
REQUEST=('Place the orange cat from image 1 on the left and the jade green teapot from image 2 on the right, '
         'side by side on one wooden table in a sunlit kitchen. Show just one cat and one teapot, no clocks or cups.')
def write(p,data):
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def peak():
    torch.cuda.synchronize()
    return {k:round(f()/1024**3,3) for k,f in (
        ('allocated_GiB',torch.cuda.max_memory_allocated),('reserved_GiB',torch.cuda.max_memory_reserved),
        ('end_allocated_GiB',torch.cuda.memory_allocated))}
def clear():
    gc.collect()
    torch.cuda.empty_cache()
    torch.cuda.reset_peak_memory_stats()
def dump_png(p,b):
    p.write_bytes(b)
    with Image.open(p) as im: im.verify()
class LocalVLM:
    def __init__(self):
        self.proc=self.model=None
        self.calls=[]
    def unload(self):
        self.model=self.proc=None
        gc.collect()
        torch.cuda.empty_cache()
    def __call__(self,prompt,images):
        return self.ask([{'type':'image','image':im} for im in images]+[{'type':'text','text':prompt}])
    @torch.inference_mode()
    def ask(self,content):
        if self.model is None:
            from transformers import AutoProcessor,Qwen3VLForConditionalGeneration
            self.proc=AutoProcessor.from_pretrained(str(QWEN))
            self.model=Qwen3VLForConditionalGeneration.from_pretrained(str(QWEN),dtype=torch.bfloat16,
                device_map={'':'cuda:0'},attn_implementation='sdpa').eval()
        for item in content:
            if item['type']=='image':
                im=item['image'].convert('RGB')
                im.thumbnail((672,672))
                item['image']=im
        x=self.proc.apply_chat_template([dict(role='user',content=content)],tokenize=True,
                add_generation_prompt=True,return_dict=True,return_tensors='pt').to('cuda')
        t=time.monotonic()
        y=self.model.generate(**x,do_sample=False,max_new_tokens=1200)
        answer=self.proc.decode(y[0,x.input_ids.shape[1]:], skip_special_tokens=True).strip()
        self.calls.append(dict(images=sum(i['type']=='image' for i in content),answer=answer,
                              elapsed=round(time.monotonic()-t,2)))
        print('VLM',len(self.calls),len(answer),flush=True)
        return answer
    def completion(self,*,messages,**kwargs):
        parts=[]
        for item in messages[0]['content']:
            if item['type']=='text':
                parts.append(item.copy())
            else:
                raw=base64.b64decode(item['image_url']['url'].split(',',1)[1])
                parts.append(dict(type='image',image=Image.open(io.BytesIO(raw)).convert('RGB')))
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.ask(parts)))])
VLM=LocalVLM()

def render(prompt,images):
    data=[]
    for im in images:
        buf=io.BytesIO()
        im.convert('RGB').save(buf,'PNG')
        data.append(buf.getvalue())
    return Image.open(io.BytesIO(GEN.generate_multi(data,prompt))).convert('RGB')
def flux_only(out):
    refs=[Path(f).read_bytes() for f in REFS]
    dump_png(out/'direct.png',GEN.generate_multi(refs,REQUEST))
    return dict(prompt=REQUEST,refs=REFS,steps=GEN.steps)
def autoref(out):
    ctx=Context(generator=GEN,mllm=QWEN.name,cache='off',save_dir=str(out/'candidates'))
    ctx._client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=VLM.completion)))
    task=dict(id='pilot',refs=REFS,prompt=REQUEST,n_refs=len(REFS))
    best=load_harness('autoref_harness').run(task,ctx)
    dump_png(out/'final.png',best)
    write(out/'trace.json',dict(task=task,record=ctx.record,calls=ctx.calls))
    assert ctx.calls['generate']==3 and ctx.calls['think']==len(VLM.calls)>0,ctx.calls
    selected=next(i for i in range(1,4) if (out/f'candidates/round_{i}.png').read_bytes()==best)
    return dict(**ctx.calls,selected=selected,steps=GEN.steps)
def genclaw(out):
    from genclaw.local import run
    run(VLM,render,out)
    return json.loads((out/'local_result.json').read_text())
def autoillustrate(out):
    from autoillustrate.local import run
    GEN.width,GEN.height=1024,576
    try:
        run(render,out)
        tok=GEN.pipe.tokenizer
        prompt=(out/'full_figure_enhanced.prompt.txt').read_text()
        text=tok.apply_chat_template([dict(role='user',content=prompt)],tokenize=False,
                                    add_generation_prompt=True,enable_thinking=False)
        return dict(prompt_tokens=len(tok(text).input_ids),max_tokens=512,output=[1024,576])
    finally:
        GEN.width=GEN.height=1024
def muses(out):
    img=HERE/'muses/results/frame000.png'
    prompt='Turn the two gray 3D cat models in this layout into '+(HERE/'muses/prompt.txt').read_text().strip()
    prompt+=('. Make a photorealistic photo of two tabby cats sitting side by side on a rug. '
        'Replace each gray model with exactly one real cat, matching its center and size. No boxes, outlines or text. Warm daylight.')
    render(prompt,[Image.open(img)]).save(out/'final.png')
    return dict(prompt=prompt,proxy=str(img),method='FLUX.2-klein RGB transfer, no SD3 or ControlNet')

def decision_json(s, *, repair=False):
    raw=s[s.index('{'):s.rindex('}')+1]
    try:
        return json.loads(raw),False
    except json.JSONDecodeError:
        if not repair: raise
        # Qwen sometimes inserts a stray backslash immediately before spaces and JSON \n.
        normalized=re.sub(r'\\[ \t]+(?=\\n)', '', raw)
        return json.loads(normalized),True

def cap(out, scripted=False, followup=False):
    from code_as_pixels.t2i import engine
    from code_as_pixels.t2i.runner import run_t2i_single
    from code_as_pixels.cli import _cmd_check
    with (out/'check.log').open('w') as f, contextlib.redirect_stdout(f):
        _cmd_check(None)
    cfg=engine.T2IConfig(backbone="longcat",model_path=str(MODEL_ROOT/'LongCat-Image'),
                         vlm_backend="local",strategy="filmstrip",seed=42)
    prompt="A studio photo of exactly four red apples on the left of two blue ceramic mugs on a light oak table. The mugs are side by side, with no other objects."
    if scripted or followup:
        # An independent smoke test ensures the sandbox and masked re-entry actually execute.
        prompt="A real photo of a large blue ceramic mug in the middle of a wooden table against a white wall."
    if followup:
        target=prompt+" There must be one clearly visible circular gold sticker centered on the front face of the blue mug, about one third of the mug's width. Preserve everything else."
        write(out/'target.json',dict(initial_prompt=prompt,controller_prompt=target))
    def ask(task,images,schema,**kwargs):
        if followup:
            # Keep LongCat conditioning fixed. Change the goal only when inspecting its first render.
            task=task.replace(prompt,target)
        if scripted:
            if 'r2' in str(images[0]):
                return dict(action='ACCEPT_AND_FINISH',diagnosis='End of scripted test')
            return dict(action='EDIT',diagnosis='Scripted intervention: recolor a central patch in gold.',
                edit_step=42,reentry_step=31,eps_mode='reuse',sde_steps=0,eta=0.0,sde_region='mask',
                code_plan='Add a gold dot to the mug, then denoise.',
                code='def edit_image(img):\n    from PIL import ImageDraw\n    out = img.copy()\n    ImageDraw.Draw(out).ellipse((211,207,301,297),fill=(220,159,48))\n    return out')
        msg=task+'\nOutput just the JSON object. Use escaped newlines in code strings. JSON Schema:\n'+json.dumps(schema)
        frames=[Image.open(p).convert('RGB') for p in images]
        for trial in range(2):
            s=VLM(msg,frames)
            try:
                d,normalized=decision_json(s,repair=followup)
                if normalized: VLM.calls[-1]['normalized_escaped_whitespace']=True
                if all(k in d for k in schema['required']): return d
            except (ValueError,TypeError):
                pass
            msg+='\nThe previous answer was invalid. Use valid JSON only. Include every required field.'
            if followup: msg+='\nKeep code short, without comments or blank lines. Use PIL.ImageDraw for basic shapes.'
        raise ValueError('invalid VLM JSON; see vlm.json')
    with patch.object(engine,'call_vlm',ask):
        trace=run_t2i_single(prompt,out,cfg)
    if scripted and trace['edits']<1:
        raise ValueError('scripted re-entry failed')
    return {k:trace[k] for k in ('prompt','steps','nfe','edits','tel')}
def cap_static(out): return cap(out,True)
def cap_followup(out): return cap(out,followup=True)

def main(names):
    assert torch.cuda.is_available()
    props=torch.cuda.get_device_properties(0)
    env=dict(gpu=props.name,total_GiB=round(props.total_memory/1024**3,2),cuda=torch.version.cuda,
             python=sys.version.split()[0],packages={pkg:md.version(pkg) for pkg in (
             'torch','torchvision','diffusers','transformers','accelerate','huggingface_hub','opencv-python-headless')})
    print(env,flush=True)
    a=torch.randn(1024,1024,device='cuda')
    assert torch.isfinite(a@a.T).all().item()
    print('GPU_TEST_PASS',flush=True)
    del a
    tasks={'flux_only':('autoref/direct',flux_only),'autoref':('autoref/gpu',autoref),
          'genclaw':('genclaw/gpu',genclaw),'autoillustrate':('autoillustrate/gpu',autoillustrate),
          'muses':('muses/gpu',muses),'cap_static':('code_as_pixels/scripted',cap_static),
          'cap':('code_as_pixels/gpu',cap)}
    if 'cap_followup' in names:
        tasks['cap_followup']=('code_as_pixels/followup',cap_followup)
    failed=[]
    for name in names or tasks:
        sub,func=tasks[name]
        if name.startswith('cap'): release(GEN)
        if name not in ('autoref','genclaw','cap'): VLM.unload()
        VLM.calls.clear()
        out=HERE/sub
        out.mkdir(exist_ok=True,parents=True)
        clear()
        torch.manual_seed(42)
        started=time.time()
        report=dict(env=env,stage=name,start=started,seed=42,status='running')
        write(out/'metrics.json',report)
        print('BEGIN',name,flush=True)
        try:
            report['result']=func(out)
            report['status']='ok'
        except Exception:
            failed.append(name)
            report.update(status='failed',error=traceback.format_exc())
            traceback.print_exc()
        finally:
            write(out/'vlm.json',VLM.calls)
            report.update(peak())
            report.update(end=time.time(),seconds=round(time.time()-started,2),vlm_calls=len(VLM.calls))
            write(out/'metrics.json',report)
            print('END',name,report['status'],peak(),report['seconds'],flush=True)
    print('failed',failed,flush=True)
    return int(bool(failed))
if __name__=='__main__':
    sys.exit(main(sys.argv[1:]))
