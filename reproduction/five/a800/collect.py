"""Check the shared GPU pilot and collect process-only peak statistics."""
from pathlib import Path
from PIL import Image
import csv,json,sys
here=Path(__file__).resolve().parent
rows=[]
outputs={'flux_only':'direct.png','autoillustrate':'full_figure_enhanced.png'}
order=['flux_only','autoref','genclaw','autoillustrate','muses','cap_static','cap','cap_followup']
for p in sorted(here.glob('five/*/*/metrics.json')):
    m=json.loads(p.read_text())
    task=m['stage']
    if m['status']!='ok':
        print('NOT COMPLETE',task,m['status'],m.get('error','').splitlines()[-1:] )
        continue
    own=json.loads((p.parent/'process.json').read_text())
    png=p.parent/outputs.get(task,'final.png')
    if png.exists():
        with Image.open(png) as im:
            size='×'.join(map(str,im.size))
            im.verify()
    else: size='not copied'
    v=own['peak_process_MiB']
    rows.append(dict(stage=task,card=own['card'],torch_peak_GiB=m['allocated_GiB'],
        torch_reserved_GiB=m['reserved_GiB'],process_GiB=round(v/1024,3) if v else '',
        process_samples=own['samples'],seconds=m['seconds'],vlm_calls=m['vlm_calls'],
        size=size,longcat_swap=own['longcat_swap'],path=p.relative_to(here)))
if rows:
    with (here/'peaks.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows,key=lambda r:order.index(r['stage'])))
    print((here/'peaks.csv').read_text())
if '--check' in sys.argv:
    # Verify artifacts and execution records. This cannot verify aesthetic quality.
    assert sorted(r['stage'] for r in rows)==sorted(order), 'missing or duplicate stages'
    for row in rows:
        path=here/row['path']
        task=row['stage']
        meta=json.loads(path.read_text())
        folder=path.parent
        assert row['size']!='not copied' and row['process_samples']>0,task
        assert len(json.loads((folder/'vlm.json').read_text()))==row['vlm_calls'],task
        if task.startswith('cap'):
            trace=json.loads((folder/'trace.json').read_text())
            edits=[step for step in trace['history'] if step.get('code_ok')]
            assert trace['edits']==len(edits)==meta['result']['edits'],task
            assert trace['nfe']==trace['steps']+sum(trace['steps']-e['applied_reentry_step'] for e in edits),task
            if task in ('cap_static','cap_followup'):
                assert edits and all(e['mask_frac']>0 for e in edits), task
                assert (folder/'final.png').read_bytes()!=(folder/'plain.png').read_bytes(), task
        if task=='autoref':
            selected=meta['result']['selected']
            with Image.open(folder/'final.png') as im, Image.open(folder/f'candidates/round_{selected}.png') as cand:
                assert im.convert('RGB').tobytes()==cand.convert('RGB').tobytes(),task
        if task=='genclaw':
            record=json.loads((folder/'local_result.json').read_text())
            assert record['draft_source']=='local_vlm' and record['status']=='completed',task
    print('Verified',len(rows),'stage records, generated images and decision traces.')
