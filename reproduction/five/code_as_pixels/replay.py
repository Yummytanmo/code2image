"""Replay the saved, reviewed decision in the project's own isolated execution code."""
import sys, json, hashlib
from pathlib import Path
from PIL import Image
import numpy as np
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'agents/code_as_pixels/src'))
from code_as_pixels.sandbox.runner import run_pixel_code
source=np.array(Image.open(here.parent/'genclaw/draft_initial.png').convert('RGB'))
action=json.loads((here/'codex_decision.json').read_text())['decision']
assert action['action']=='EDIT'
code=action['code']
if hashlib.sha256(code.encode()).hexdigest() != '376a7cd5ae11133895fd72a1cdd5b57b3570090e723fcd88516cdd6581e6d9d7':
    raise RuntimeError('Review the new action before executing it.')
result,err=run_pixel_code(code,source,allow_extended=False,timeout=30)
assert result is not None,err
def counts(rgb):
    def runs(y,val):
        row=(rgb[y]==val).all(axis=1)
        return int(np.sum(row & ~np.r_[False,row[:-1]]))
    return [runs(85,[234,52,52]),runs(230,[20,99,219])]
report=dict(before=counts(source),after=counts(result),changed_pixels=int((result!=source).any(axis=2).sum()))
assert report['before']==[5,2] and report['after']==[5,3],report
Image.fromarray(result).save(here/'codex_edit.png')
(here/'codex_check.json').write_text(json.dumps(report,indent=2)+'\n')
print(report)
