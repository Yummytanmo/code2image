"""Join UTC nvidia-smi samples to each stage's PyTorch peak. Values in GiB."""
import csv, json
from pathlib import Path
from datetime import datetime, timezone
here = Path(__file__).resolve().parent
samples=[]
for path in sorted(here.glob("monitor-*.csv")):
    with path.open() as f:
        for row in csv.reader(f):
            if len(row)!=4 or not row[2].strip().isdigit(): continue
            stamp,idx,used,total=row
            utc=datetime.strptime(stamp.strip(),"%Y/%m/%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)
            samples.append((utc.timestamp(),int(used),path.name))
lines=[]
for path in sorted(here.glob("*/*/metrics.json")):
    rep=json.loads(path.read_text())
    if "end" not in rep: continue
    window=[e for e in samples if rep['start']<=e[0]<=rep['end']]
    job_logs=sorted(set(e[2] for e in window))
    lines.append(dict(task=rep['stage'],status=rep['status'],card=rep['env']['gpu'],
       torch_allocated_GiB=rep['allocated_GiB'],torch_reserved_GiB=rep['reserved_GiB'],
       nvidia_smi_GiB=round(max(r[1] for r in window)/1024,3) if window else None,
       n_samples=len(window),elapsed_sec=rep['seconds'],vlm=rep['vlm_calls'],
       log=','.join(job_logs),details=path.relative_to(here).as_posix()))
if not lines:
    raise SystemExit("No completed stages to collect")
with (here/'peaks.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(lines[0]))
    w.writeheader()
    w.writerows(lines)
print((here/'peaks.csv').read_text())
