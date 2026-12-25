from pool import *
from mochi.personal import calibrate,direct_errors
from mochi.adapt import Residual
from collections import defaultdict,Counter
def groups(split):
 target=records(split)
 held={r['key'] for r in target}
 skip={r['ref'] for r in target}
 grouped=defaultdict(list)
 seen=defaultdict(set)
 for row in records(split,'all'):
    s=row['speaker']
    if row['key'] in held or row['ref'] in skip or row['ref'] in seen[s]:continue
    seen[s].add(row['ref'])
    grouped[s].append(row)
 for speaker in sorted(grouped):
    cal=sorted(grouped[speaker],key=lambda r:len(r['ref'])>36)[:16]
    if len(cal)<16: raise RuntimeError(('not enough',len(cal)))
    yield cal[:12],cal[12:],[r for r in target if r['speaker']==speaker]
def data(m,rows):
 with torch.no_grad():return [(hidden(m,x)[0],x['ref']) for x in rows]
def main():
 start=time.time()
 split='test'
 todo=list(groups(split))
 print('jobs',len(todo),'clips',sum(len(u)+len(v) for u,v,w in todo),'test',sum(len(w) for u,v,w in todo),flush=True)
 m=Network('models')
 logpath=Path('runs/personal.jsonl')
 n=0 if not logpath.exists() else len(logpath.read_text().splitlines())
 for i,(tr,va,te) in enumerate(todo):
    if i<n:continue
    train=data(m,tr);valid=data(m,va);test=data(m,te)
    path=f'runs/research-local-{i}.pt'
    log=calibrate(m,train,valid,path,epochs=5,lr=.0015)
    op=Residual.load(path) if log['saved'] else None
    before=direct_errors(m,test)
    after=direct_errors(m,test,op)
    # Never fit on evaluation footage. Each participant has a distinct layer.
    res=dict(idx=i,ntrain=len(tr),nvalid=len(va),validation=log,raw=before,personal=after)
    with logpath.open('a') as f:f.write(json.dumps(res)+'\n')
    print(i+1,'of',len(todo),'kept',log['chosen'],round(time.time()-start,1),'s',flush=True)
if __name__=='__main__':main()
