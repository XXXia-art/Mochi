"""Measure warm vision-only CPU cost, no cameras, file access excluded from timing."""
import csv, hashlib, json, statistics, sys, time
from pathlib import Path

root = Path(__file__).resolve().parent.parent
kind = sys.argv[1]
assert kind in ("old", "new")
app = root / ("mochi_zh" if kind=="new" else "history/qwen3/mochi_zh")
sys.path.insert(0, str(app))
if kind == "new":
    from run import configure_inference, DEFAULT_THREADS
    configure_inference(DEFAULT_THREADS)
import torch, cv2
if kind == "old":
    torch.set_num_threads(4)
    cv2.setNumThreads(1)
from mochi.recognize import Reader, difference
from mochi.video import read_crops

refs=list(csv.DictReader((root/'compare25/results/pairs.csv').open(encoding='utf-8-sig')))
previous=[json.loads(s) for s in (root/'history/qwen3/lm25/visual.jsonl').read_text(encoding="utf-8").splitlines()]
assert len(previous)==len(refs)==60
def load(row):
    file=root/'train5090/sets/benchmark'/(row['id']+'.avi')
    assert hashlib.sha256(file.read_bytes()).hexdigest()==row['sha256']
    return read_crops(file)
data=[load(r) for r in previous]
reader=Reader(root/'mochi_zh/models')
def predict(x):
    return reader.recognize(reader.features(x),beam=6)
predict(data[0])
rows=[]
for i,(x,ref,old) in enumerate(zip(data,refs,previous)):
    start=time.perf_counter()
    cpu=time.process_time()
    res=predict(x)
    cpu=time.process_time()-cpu
    wall=time.perf_counter()-start
    assert ref['id']==old['id'] and len(x)==old['frames']
    rows.append(dict(id=ref['id'],frames=len(x),text_match=res['text']==old['text'],candidate_match=res['candidates']==old['candidates'],errors=difference(ref['ref'],res['text'])[0],cpu_s=cpu,wall_s=wall))
    if (i+1)%10==0: print(kind,i+1,round(sum(r['wall_s'] for r in rows),2),flush=True)
def total(k):
    return sum(r[k] for r in rows)
stat=dict(threads=torch.get_num_threads(),frames=total('frames'),matches=total('text_match'),same_top3=total('candidate_match'),errors=total('errors'),chars=sum(len(r['ref']) for r in refs),cpu_s=total('cpu_s'),wall_s=total('wall_s'),mean_cores=total('cpu_s')/total('wall_s'),median_wall_s=statistics.median(r['wall_s'] for r in rows),median_cpu_s=statistics.median(r['cpu_s'] for r in rows))
print(stat)
(root/'low_cpu'/(kind+'-rerun.json')).write_text(json.dumps(dict(summary=stat,details=rows),indent=2))
