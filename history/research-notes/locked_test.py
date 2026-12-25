from experiment import *
from mochi.recognize import rerank,difference
from mochi.search import search
from mochi.phrase import pronunciation
from dataclasses import asdict
@torch.inference_mode()
def main():
 m=Network('models');rows=records('test');start=time.time()
 dest=Path('runs/test-free.jsonl')
 i0=0
 if dest.exists():
    saved=[json.loads(line) for line in dest.open()]
    for rr,ss in zip(rows,saved):
      assert rr['key']==ss['key']
      rr.update(ss)
    i0=len(saved)
 print('start',i0,len(rows),flush=True)
 with dest.open('a') as f:
  for i,r in enumerate(rows):
    if i<i0:continue
    h=hidden(m,r)
    logits=m.ctc(h)[0]
    seq=m.greedy(logits)
    paths=search(m,h,logits,beam=6,ctc_weight=.30,reverse=.25,pool=24)
    ranked=rerank(paths)
    rec=dict(key=r['key'],speaker=r['speaker'],ref=r['ref'],short=r['short'])
    rec['direct']=m.text(seq)
    rec['forward']=m.text(max(paths,key=lambda x:x.rank(ctc=.30,reverse=0.)).ids) if paths else ''
    rec['two']=m.text(paths[0].ids) if paths else ''
    rec['final']=m.text(ranked[0].ids) if ranked else ''
    rec['top3']=[m.text(p.ids) for p in ranked[:3]]
    rec['agree']=difference(rec['final'],rec['direct'])[1]
    rec['matches']=difference(rec['final'],rec['ref'])[1]
    rec['duration']=len(h[0])/25
    f.write(json.dumps(rec,ensure_ascii=False)+'\n');f.flush()
    r.update(rec)
    if (i+1)%25==0 or i+1==len(rows):print('done',i+1,round(time.time()-start,1),flush=True)
 for flag in [True,False,None]:
    batch=[r for r in rows if r['short']==flag or flag==None]
    for k in ['direct','forward','two','final']:
     print(flag,k,summarize(batch,k))
if __name__=='__main__':main()
