"""Audit the pairing controls and merge the two independently shuffled evaluation sets."""
import csv, json, hashlib
from pathlib import Path
from PIL import Image
from eval_pairs import PROMPTS, digest, pixels
here=Path(__file__).resolve().parent
root=here/'results'
def read(path):
    return json.loads(path.read_text())
def save(path, data):
    (here/path).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def table(path, rows):
    with (here/path).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def audit():
    runs=[]
    for cid,case in PROMPTS.items():
        g,cc,ff,lc=[root/arm/cid for arm in ('genclaw','color','formatted','cap')]
        meta,col,cap=[read(p/'metrics.json') for p in (g,cc,lc)]
        assert all(m['status']=='ok' and m['seed']==42 and m['prompt']==case['prompt'] for m in (meta,col,cap))
        assert meta['draft_ready'] and meta['model']==col['model']=='gpt-6.2-sol'
        assert (cc/'plain.png').read_bytes()==(g/'plain.png').read_bytes()
        assert (cc/'final.png').read_bytes()==(ff/'final.png').read_bytes()
        for p in [g,ff,lc]:
            for im in ('plain.png','final.png'):
                with Image.open(p/im) as image:
                    assert image.size==(1024,1024)
                    image.verify()
        assert (g/'draft.svg').is_file()
        assert col['draft_sha256']==hashlib.sha256((g/'draft.png').read_bytes()).hexdigest()
        for group,direct,ref in [
            ('raw',g/'flux_plain.json',g/'flux_guided.json'),
            ('formatted',ff/'flux_plain.json',cc/'flux_color.json')]:
            a,b=read(direct),read(ref)
            assert a['input']['seed']==b['input']['seed']==42
            assert a['input']['prompt']==b['input']['prompt']==(case['prompt'] if group=='raw' else col['i2i_prompt'])
            assert not a['input']['image_sha256'] and b['input']['image_sha256']
            assert a['steps']==b['steps']==4 and a['gpu']==b['gpu']==5
            if group=='raw':
                draft_hash=b['input']['image_sha256']
            else: assert draft_hash==b['input']['image_sha256']
            runs.append(dict(id=cid,arm=group,gpu=5,nfe='4 + 4',vlm=(len([r for r in meta['calls'] if r['step'] not in ('final','plain')]) if group=='raw' else 1),edits='',code_errors='',review=meta['review']['verdict'] if group=='raw' else '',peak_GiB=max(a['peak_GiB'],b['peak_GiB']),direct_s=a['seconds'],guided_s=b['seconds'],pair_s=round(a['seconds']+b['seconds'],3)))
        tr=read(lc/'trace.json')
        assert tr['steps']==50 and tr['seed']==42 and tr['strategy']=='filmstrip' and cap['gpu']==7
        good=[x for x in tr['history'] if x.get('code_ok')]
        assert len(good)==tr['edits']==cap['edits']
        assert cap['nfe']==50+sum(50-x['applied_reentry_step'] for x in good)
        if not good: assert digest(pixels(lc/'plain.png'))==digest(pixels(lc/'final.png'))
        runs.append(dict(id=cid,arm='cap',gpu=7,nfe=cap['nfe'],vlm=cap['vlm_calls'],edits=cap['edits'],code_errors=cap['code_failures'],review='/'.join(x['action'] for x in tr['history']),peak_GiB=cap['peak_GiB'],direct_s='',guided_s='',pair_s=cap['seconds']))
    table('runs.csv',runs)
    return runs

def combine():
    names={('genclaw','plain'):'A',('genclaw','final'):'B',('formatted','plain'):'C',
           ('formatted','final'):'D',('cap','plain'):'E',('cap','final'):'F'}
    scores={}
    for group in ('blind','extra'):
        for r in read(here/group/'scores.json')['details']:
            scores.setdefault(r['id'],{})[names[r['method'],r['variant']]]=r
    assert set(scores)==set(PROMPTS) and all(len(s)==6 for s in scores.values())
    for cid,rows in scores.items():
        for item in rows.values():
            assert item['sha256']==digest(pixels(root/item['path']))
    save('observations.json',scores)
    comparisons=[('GenClaw','A','D'),('Code as Pixels','E','F'),('SVG / raw','A','B'),('SVG / formatted','C','D'),('Prompt / no SVG','A','C'),('Prompt / SVG','B','D')]
    summary=[]
    for desc,a,b in comparisons:
        for group,metric in [('all','count'),('counting','count'),('spatial_count_attr','count'),('spatial_count_attr','position'),
                         ('spatial_count_attr','joint'),('all','joint'),('all','photo'),('all','strict')]:
            ids=[k for k,c in PROMPTS.items() if group=='all' or c['tag']==group]
            pairs={k:[scores[k][v][metric] for v in (a,b)] for k in ids}
            x,y=map(sum,zip(*pairs.values()))
            n=len(ids)
            up=[k for k,t in pairs.items() if t==[0,1]]
            down=[k for k,t in pairs.items() if t==[1,0]]
            summary.append(dict(comparison=desc,pair=a+b,group=group,metric=metric,n=n,base=x,test=y,
                          base_pct=x*100/n,test_pct=y*100/n,delta_pp=(y-x)*100/n,wins=len(up),ties=n-len(up)-len(down),losses=len(down),
                          improved=' '.join(up),regressed=' '.join(down)))
    table('comparison.csv',summary)
    save('comparison.json',summary)
    return scores,summary

def api():
    usage=[json.loads(row) for row in (here/'usage.jsonl').read_text().splitlines()]
    report=[]
    for tag in ['genclaw','color','cap']:
        rows=[r for r in usage if r['tag'].split('/')[0]==tag and r.get('status')=='completed']
        assert all(r['served']=='gpt-6.2-sol' for r in rows) and len(rows)>=8
        report.append(dict(arm=tag,calls=len(rows),input_tokens=sum(r['usage']['input_tokens'] for r in rows),
            output_tokens=sum(r['usage']['output_tokens'] for r in rows),seconds=round(sum(r['elapsed'] for r in rows),1)))
    table('api_usage.csv',report)
    print(report)
if __name__=='__main__':
    runs=audit()
    api()
    scores,summary=combine()
    print('Verified',len(runs),'runs and',sum(map(len,scores.values())),'evaluations')
    for r in summary:
        if r['group']=='all' or r['metric']=='position':
            print(r['pair'],r['metric'],r['base'],r['test'],r['delta_pp'])
