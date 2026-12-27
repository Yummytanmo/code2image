import sys,os,time,traceback,json
from pair_api import cases,post,MODEL,HERE
method=sys.argv[1]
assert method in ('genclaw','cap','draft','render','color')
fail=[]
for case in cases:
    key,p=case['id'],case['prompt']
    if sys.argv[2:] and key not in sys.argv[2:]:continue
    print(time.strftime('%H:%M:%S'),method,key,p,flush=True)
    os.environ['PAIR_CASE']=key
    try:
        if method=='cap':
            result=post(28977,'/run',dict(id=key,prompt=p,seed=42),timeout=1500)
        elif method=='color':
            os.environ['PAIR_ARM']='color'
            import genclaw_color
            result=genclaw_color.run(key,p,42,MODEL)
        else:
            if method=='render':
                # The independent sketch worker saves a reviewed draft before the GPU pair is run.
                file=HERE/'results/genclaw'/key/'metrics.json'
                for _ in range(180):
                    state=json.loads(file.read_text()) if file.exists() else {}
                    if state.get('status') in ('ok','prepared','failed'):
                        break
                    time.sleep(3)
                if state.get('status') not in ('ok','prepared'):
                    raise RuntimeError(f"No reviewed draft for {key}")
            import genclaw_pair
            result=genclaw_pair.run(key,p,42,MODEL,draft_only=method=='draft')
        print('OK',key,result.get('seconds'),result.get('edits'),result.get('nfe'),flush=True)
    except Exception as e:
        fail.append(key)
        traceback.print_exc(limit=5)
        if len(fail)>=2 and key==cases[1]['id']: break
print('failed',fail)
sys.exit(bool(fail))
