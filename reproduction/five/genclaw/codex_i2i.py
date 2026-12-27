"""GenClaw I2ITool, Code as Pixels' corrected fixture and AutoIllustrate's Codex transport."""
from pathlib import Path
import io,json,os,sys,shutil
from unittest.mock import patch
from PIL import Image
from local import ROOT,SRC,HERE,WORK,FINISH
out=HERE/'codex'
out.mkdir(parents=True,exist_ok=True)
src=HERE.parent/'code_as_pixels/codex_edit.png'
sys.path[:0]=[str(SRC),str(ROOT/'hybrid/AutoIllustrate/scripts')]
import enhance
WORK.mkdir(exist_ok=True,parents=True)
cfgfile=WORK/'i2i.yaml'
cfgfile.write_text('{}\n')
os.environ.update(PYTHON_DOTENV_DISABLED='1',GENCLAW_CONFIG_PATH=str(cfgfile),
                  CC_GENCLAW_IMAGE_PROVIDER='gemini_openai',GEMINI_I2I_MODEL_NAME='codex-imagegen-adapter',
                  OPENAI_MODEL_NAME='unused',CODE_LLM_ENABLED='false',
                  CC_GENCLAW_RUNS_DIR=str(WORK/'i2i_session'))
from cc_genclaw.tools import I2ITool
from cc_genclaw.tools._image_gen import core as images
from cc_genclaw.runtime.session_dir import reset_session_dir
reset_session_dir(str(WORK/'i2i_session'))
def transport(prompt,refs,model,cfg):
    assert len(refs)==1 and Path(refs[0]).resolve()==src
    (out/'prompt.txt').write_text(prompt+'\n')
    buf=io.BytesIO()
    with Image.open(src) as im:
        im.convert('RGB').save(buf,'JPEG',quality=97)
    image=Path(images._output_path())
    image.parent.mkdir(parents=True,exist_ok=True)
    rc=enhance._call_codex('1536x960',buf.getvalue(),prompt,image,out)
    if rc: raise RuntimeError(f'Codex imagegen exit={rc}')
    return str(image)
with patch.dict(images._PROTOCOL_HANDLERS,{'openai_chat':transport}),patch.object(images,'_MAX_RETRIES',0):
    reply=I2ITool().execute(dict(prompt=FINISH,image_path=str(src)))
data=json.loads(reply.content)
if data.get('status')!='success': raise RuntimeError(data.get('error'))
shutil.copyfile(data['final_path'],out/'final.png')
with Image.open(out/'final.png') as im:
    print('I2ITool passed',im.size)
