"""Check local models, tokenizer and installed dependencies without touching CUDA."""
import ast, sys, json, subprocess
from pathlib import Path
from importlib.metadata import version
from PIL import Image
from gpu_pilot import ROOT, HERE, QWEN, MODEL_ROOT
import torch, torchvision, cv2
from diffusers import Flux2KleinPipeline,LongCatImagePipeline
from transformers import Qwen3VLForConditionalGeneration, AutoProcessor,AutoTokenizer, Qwen2VLProcessor
from code_as_pixels.t2i.runner import run_t2i_single
from code_as_pixels.sandbox.runner import run_pixel_code
from code_as_pixels.cli import _cmd_check
import numpy as np
_cmd_check(None)
for name in ('FLUX.2-klein-4B','LongCat-Image'):
    model=MODEL_ROOT/name
    obj=json.loads((model/'model_index.json').read_text())
    for k in obj:
        if not k.startswith('_') and isinstance(obj[k],list): assert (model/k).is_dir(),k
    tok=AutoTokenizer.from_pretrained(model/'tokenizer',local_files_only=True)
    print(name,obj['_class_name'],tok.__class__.__name__,len(tok('test').input_ids))
    if name.startswith('LongCat'):
        processor=Qwen2VLProcessor.from_pretrained(model/'text_processor',local_files_only=True)
        print(processor.__class__.__name__)
proc=AutoProcessor.from_pretrained(str(QWEN),local_files_only=True)
msg=[{'role':'user','content':[{'type':'image','image':Image.new('RGB',(512,512))},{'type':'text','text':'test'}]}]
x=proc.apply_chat_template(msg,tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt')
print('Qwen3-VL',list(x.keys()))
code=next(n.value for n in ast.walk(ast.parse((HERE/'gpu_pilot.py').read_text())) if isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value.startswith('def edit_image'))
a=np.zeros((512,512,3),dtype=np.uint8)
result,err=run_pixel_code(code,a,allow_extended=False,timeout=30)
assert result is not None and np.any(result!=a),err
print('OK: tokenization, model directory layout, and actual isolated edit_image call. No model inference.')
