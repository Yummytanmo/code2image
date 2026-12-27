"""Follow this experiment's existing rjob, store terminal state and validate results. Never submit jobs."""
import datetime as dt, fcntl, json, os, re, subprocess, sys, time
from pathlib import Path
base=Path(__file__).resolve().parent
job=sys.argv[1]
assert re.fullmatch(r'c2i-five-[0-9-]+',job)
work=base.parent/'.runtime/five'
lock=(work/(job+'.pid')).open('a+')
fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
lock.seek(0); lock.truncate()
print(os.getpid(),file=lock,flush=True)

def rjob(*args):
    try:
        r=subprocess.run(['/usr/local/bin/rjob',*args],capture_output=True,text=True,timeout=45)
        if r.returncode: return ''
        return r.stdout+r.stderr
    except subprocess.TimeoutExpired:
        return ''
def update(data):
    tmp=base/'job.json.tmp'
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    tmp.replace(base/'job.json')
failures=0
while True:
    status=rjob('get',job)
    match=re.search(r'\brjob '+re.escape(job)+r'[^\n]*?:\s*(\w+)',status)
    if not match:
        failures+=1
        if failures>=15:
            update(dict(job=job,status='query failed',time=dt.datetime.now().astimezone().isoformat()))
            sys.exit(2)
        time.sleep(120)
        continue
    failures=0
    state=match[1]
    data=dict(job=job,status=state,time=dt.datetime.now().astimezone().isoformat())
    print(data,flush=True)
    update(data)
    if state.lower() in ('succeeded','failed','stopped','canceled','cancelled','terminated','completed','deleted'):
        lines=rjob('logs','job',job,'-n','350').splitlines()
        logs=[s[:400] for s in lines if re.search(r'GPU_TEST_PASS|\b(?:BEGIN|END) (?:autoref|genclaw|flux_only|autoillustrate|muses|cap_static|cap)\b|^failed |(?:Error|Exception):',s)]
        (base/'terminal.log').write_text('\n'.join(logs)+'\n')
        stages={}
        for p in base.glob('*/*/metrics.json'):
            obj=json.loads(p.read_text())
            if 'stage' in obj:
                stages[obj['stage']]=obj.get('status')
        data.update(cuda_test=any('GPU_TEST_PASS' in s for s in logs),stages=stages)
        if stages:
            data['collected']=subprocess.run([sys.executable,str(base/'collect.py')]).returncode==0
        data['validated']=bool(data['cuda_test'] and len(stages)==7 and all(s=='ok' for s in stages.values()) and state.lower()=='succeeded')
        update(data)
        break
    time.sleep(30 if state.lower()=='running' else 150)
