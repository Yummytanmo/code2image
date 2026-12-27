"""Write a local, self-contained viewer (images are linked relative to the results folder)."""
import json
from summarize import here, root, read, table, save, PROMPTS
from eval_pairs import annotate

def check_reviews():
    rows=[]
    groups={}
    for directory in ['blind','extra']:
        folder=here/directory
        primary=read(folder/'ratings.json')
        second=read(folder/'second.json')
        key=read(folder/'key.json')
        assert set(primary)==set(second)==set(PROMPTS)
        for cid in PROMPTS:
            assert len(key[cid])==len(primary[cid])==len(second[cid])
            for i,slot in enumerate(key[cid]):
                x,y=[annotate(PROMPTS[cid],r[cid][i]) for r in [primary,second]]
                groups.setdefault((slot['method'],slot['variant']),[]).append((x,y))
                rows.append(dict(id=cid,file=slot['path'],same_counts=int(x['counts']==y['counts']),
                    same_position='' if x['position'] is None else int(x['position']==y['position']),
                    same_photo=int(x['photo']==y['photo']),primary=primary[cid][i],second=second[cid][i]))
    table('review_comparison.csv',rows)
    stability=[]
    for (arm,version),items in groups.items():
        for m in ('count','position','joint','photo','strict'):
            votes=[(a[m],b[m]) for a,b in items if a[m] is not None]
            stability.append(dict(arm=arm,variant=version,metric=m,n=len(votes),
                                  primary=sum(a for a,b in votes),second=sum(b for a,b in votes),
                                  agree=sum(a==b for a,b in votes)))
    table('sensitivity.csv',stability)
    for field in ('same_counts','same_position','same_photo'):
        vals=[r[field] for r in rows if r[field]!='']
        print(field,sum(vals),len(vals))
    for r in rows:
        if 0 in (r['same_counts'],r['same_position'],r['same_photo']): print(r)

def build():
    data={'summary':read(here/'comparison.json'),'results':read(here/'observations.json'),'cases':PROMPTS}
    for k,t in data['cases'].items():
        cap=root/'cap'/k
        trace=read(cap/'trace.json')
        t['steps']=[dict(n=e['round'],edit=e['applied_edit_step'],back=e['applied_reentry_step']) for e in trace['history'] if e.get('code_ok')]
        t['nfe']=trace['nfe']
        t['last']=trace['history'][-1]['action']
        t['color']=read(root/'color'/k/'metrics.json')['i2i_prompt']
    html=(here/'viewer.html.in').read_text().replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))
    (here/'compare.html').write_text(html)
if __name__=='__main__':
    check_reviews()
    build()
