"""Measure a single process on a shared 80 GiB A800 and leave other tenants untouched."""
import json, os, sys, time, threading, subprocess, functools
from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch
import torch
import gpu_pilot as gp
from code_as_pixels.t2i import runner

device=int(os.environ['CUDA_VISIBLE_DEVICES'])
assert device in (5,7)
cap=40
GIB=1024**3
def guard():
    torch.cuda.empty_cache()
    available=(torch.cuda.mem_get_info()[0]+torch.cuda.memory_reserved())/GIB
    print('Shared card',device,'free plus own reserved GiB',round(available,2),flush=True)
    if available < cap+7: raise RuntimeError('Insufficient headroom on shared card')
def monitor(done,rows):
    while not done.is_set():
        try:
            out=subprocess.check_output(['nvidia-smi','-i',str(device),'--query-compute-apps=pid,used_gpu_memory',
                '--format=csv,noheader,nounits'],text=True,timeout=5)
            for line in out.splitlines():
                pid,amount=line.split(',')[:2]
                if pid.strip()==str(os.getpid()):
                    rows.append((time.time(),int(amount.strip())))
        except (ValueError,IndexError,subprocess.SubprocessError):
            pass
        done.wait(.35)
def wrap(fn,swap=False):
    @functools.wraps(fn)
    def measured(out):
        guard()
        done=threading.Event()
        rows=[]
        th=threading.Thread(target=monitor,args=(done,rows),daemon=True)
        th.start()
        try:
            kwargs=functools.partial(runner.create_backbone,low_vram=True)
            with patch.object(runner,'create_backbone',kwargs) if swap else nullcontext():
                return fn(out)
        finally:
            done.set()
            th.join(6)
            gp.write(out/'process.json',dict(card=device,torch_limit_GiB=cap,longcat_swap=swap,
                peak_process_MiB=max((x[1] for x in rows),default=None),samples=len(rows)))
    return measured
assert torch.cuda.device_count()==1
torch.cuda.set_per_process_memory_fraction(cap*GIB/torch.cuda.get_device_properties(0).total_memory)
guard()
for fn in ('flux_only','autoref','genclaw','autoillustrate','muses','cap_static','cap'):
    setattr(gp,fn,wrap(getattr(gp,fn),swap=fn=='cap'))
# The upstream fixed-action test delegates to cap(). Avoid nesting wrappers or enabling swap in it.
gp.cap_static=wrap(lambda out: gp.cap.__wrapped__(out,True))
gp.cap_followup=wrap(lambda out: gp.cap.__wrapped__(out,followup=True),swap=True)
sys.exit(gp.main(sys.argv[1:]))
