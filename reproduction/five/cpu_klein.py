"""Low-RAM CPU test of the same FLUX.2 Klein checkpoint with disk-backed BF16 tensors."""
import os, time, sys, gc, json, io, argparse
from pathlib import Path
os.environ.update(HF_HUB_OFFLINE='1',TOKENIZERS_PARALLELISM='false',OPENBLAS_NUM_THREADS='1')
start=time.monotonic()
from PIL import Image
import torch
from accelerate import init_empty_weights
from diffusers import Flux2KleinPipeline,Flux2Transformer2DModel,AutoencoderKLFlux2,FlowMatchEulerDiscreteScheduler
from transformers import AutoTokenizer,Qwen3ForCausalLM,AutoConfig
from safetensors.torch import load_file
from gpu_pilot import GEN,REFS,REQUEST,HERE,MODEL_ROOT
torch.set_num_threads(2)
torch.set_num_interop_threads(1)
torch.manual_seed(42)
repo=MODEL_ROOT/'FLUX.2-klein-4B'
def mapped(model,sub):
    tensors={}
    for p in sorted((repo/sub).glob('*.safetensors')):
        tensors.update(load_file(str(p),device='cpu'))
    if 'model.embed_tokens.weight' in tensors and 'lm_head.weight' not in tensors:
        tensors['lm_head.weight']=tensors['model.embed_tokens.weight']
    model.load_state_dict(tensors,strict=True,assign=True)
    assert all(p.device.type=='cpu' and p.dtype==torch.bfloat16 for p in model.parameters())
    print('Loaded',sub,'elapsed',round(time.monotonic()-start,1),flush=True)
    return model.eval()

def load():
    with init_empty_weights():
        enc=Qwen3ForCausalLM(AutoConfig.from_pretrained(repo/'text_encoder'))
        trans=Flux2Transformer2DModel.from_config(Flux2Transformer2DModel.load_config(repo/'transformer'))
        vae=AutoencoderKLFlux2.from_config(AutoencoderKLFlux2.load_config(repo/'vae'))
    return Flux2KleinPipeline(
        scheduler=FlowMatchEulerDiscreteScheduler.from_pretrained(repo/'scheduler'),
        tokenizer=AutoTokenizer.from_pretrained(repo/'tokenizer'),
        vae=mapped(vae,'vae'),text_encoder=mapped(enc,'text_encoder'),
        transformer=mapped(trans,'transformer'),is_distilled=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('case',nargs='?',choices=['autoref','genclaw','muses'],default='autoref')
    args=parser.parse_args()
    dest=HERE/args.case/'cpu'
    dest.mkdir(exist_ok=True)
    if args.case=='autoref':
        refs=list(map(Path,REFS))
        prompt=REQUEST
    elif args.case=='genclaw':
        from genclaw.local import FINISH
        refs=[HERE/'code_as_pixels/codex_edit.png']
        prompt=FINISH
    else:
        refs=[HERE/'muses/results/frame000.png']
        prompt='Turn this 3D preview into a realistic photograph of two tabby cats facing each other, side by side on a rug. Replace each gray model with one cat, preserving its position and size.'
    images=[]
    for p in refs:
        im=Image.open(p).convert('RGB')
        im.thumbnail((320,320))
        buf=io.BytesIO()
        im.save(buf,'PNG')
        images.append(buf.getvalue())
    pipeline=load()
    import low_ram
    low_ram.prepare(pipeline,repo,HERE.parent/".runtime/five/cpu-cache")
    pipeline.set_progress_bar_config(disable=True)
    def hook(name):
        def trace(*unused):
            print(name,round(time.monotonic()-start,1),flush=True)
        return trace
    for i,layer in enumerate(pipeline.text_encoder.model.layers):
        if i%6==0: layer.register_forward_pre_hook(hook('Qwen layer '+str(i)))
    pipeline.vae.encoder.register_forward_pre_hook(hook('reference encoder'))
    pipeline.vae.decoder.register_forward_pre_hook(hook('output decoder'))
    for i,layer in enumerate(pipeline.transformer.single_transformer_blocks):
        if i%5==0: layer.register_forward_pre_hook(hook('transformer layer '+str(i)))
    def step(pipe,i,t,k):
        print('Denoised',i+1,'elapsed',round(time.monotonic()-start,1),flush=True)
        return k
    def call(**kwargs): return pipeline(**kwargs,max_sequence_length=128,callback_on_step_end=step)
    GEN.width,GEN.height=384,384 if args.case!='genclaw' else 240
    GEN.pipe=call
    with torch.inference_mode():
        png=GEN.generate_multi(images,prompt)
    (dest/'direct.png').write_bytes(png)
    log=dict(device='cpu',model=GEN.name,inputs=[str(p.relative_to(HERE.parent)) for p in refs],
             max_side=320,seed=42,steps=4,text_limit=128,output=[GEN.width,GEN.height],prompt=prompt,seconds=round(time.monotonic()-start,1))
    (dest/'result.json').write_text(json.dumps(log,indent=2)+'\n')
    print('OK',log)
if __name__=='__main__': main()
