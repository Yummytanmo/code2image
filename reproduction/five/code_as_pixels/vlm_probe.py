"""One official, read-only Codex VLM call on a synthetic, pre-rendered draft. No diffusion."""
import sys, time, json, os
from pathlib import Path
from PIL import Image
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'agents/code_as_pixels/src'))
from code_as_pixels.vlm.client import call_vlm
from code_as_pixels.t2i.strategies import FILMSTRIP_SCHEMA
src=here.parent/'genclaw/draft_initial.png'
w,h=Image.open(src).size
prompt=f"""The attached {w} x {h} RGB preview at step 34 is the only cached preview. The target is exactly five red balloons and three blue balloons over grass. Count the red and blue balloons in the image. If the counts are wrong, choose EDIT, and provide Python code defining def edit_image(img): to correct the count by drawing the missing balloon in an empty space on a copy of this PIL RGB image. Match the color and size of a neighbor. Use PIL ImageDraw only, no disk, no tools, no network. Return the PIL image. Use edit_step=34, reentry_step=18, eps_mode='fresh', sde_steps=3, eta=0.5 and sde_region='mask'. If counts are already correct, choose ACCEPT_AND_FINISH and set code to an empty string. Explain your observation in diagnosis. Return the JSON object."""
(here/'codex_prompt.txt').write_text(prompt)
model=os.getenv('CAP_VLM_MODEL','gpt-6.3-astra')
start=time.monotonic()
result=call_vlm(prompt,[src],FILMSTRIP_SCHEMA,backend='codex',model=model,timeout=130,retries=1)
(here/'codex_decision.json').write_text(json.dumps(dict(model=model,elapsed=round(time.monotonic()-start,2),decision=result),indent=2)+'\n')
print(result['action'],result['diagnosis'][:280])
