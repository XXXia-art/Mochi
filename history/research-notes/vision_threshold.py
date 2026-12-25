from experiment import *
from mochi.recognize import difference
def token_support(net,h,ids,logits=None):
    if len(ids)==0:return []
    if logits is None:logits=net.ctc(h)[0]
    p=logits.log_softmax(-1)
    # Align a character path using Viterbi over interleaved blank states.
    table=torch.tensor([0]+[k for c in ids for k in (c,0)],device=p.device)
    obs=p[:,table]
    n=obs.size(1)
    prev=p.new_full((n,),-1e15)
    prev[0]=0
    allow=torch.zeros_like(prev,dtype=torch.bool)
    allow[2:]=(table[2:]!=0)&(table[2:]!=table[:-2])
    history=[]
    for x in obs:
        one=torch.nn.functional.pad(prev[:-1],(1,0),value=-1e15)
        two=torch.nn.functional.pad(prev[:-2],(2,0),value=-1e15)
        val,how=torch.stack([prev,one,two.masked_fill(~allow,-1e15)]).max(0)
        prev=val+x
        history.append(how)
    dst=n-1 if prev[-1]>=prev[-2] else n-2
    hist=torch.stack(history).tolist()
    peak=[-100. for _ in ids]
    ev=obs.tolist()
    for t in range(len(hist)-1,-1,-1):
        if dst%2:peak[dst//2]=max(peak[dst//2],ev[t][dst])
        dst-=hist[t][dst]
    def forced(rev):
        labels=ids[::-1] if rev else ids
        x=torch.tensor([net.eos]+list(labels[:-1]),device=p.device)[None]
        logits=net.decoder(h,reverse=rev).run(x)[0][0]
        vals=logits[torch.arange(len(ids),device=p.device),list(labels)].tolist()
        return vals[::-1] if rev else vals
    fwd,rev=forced(False),forced(True)
    return list(zip(peak,fwd,rev))
def valresults():
    results={}
    for d in map(json.loads,open('runs/val-base-6-0.3.jsonl')):
        best=max(d['paths'],key=lambda p:.1*p['ctc']+.9*(.75*p['forward']+.25*p['backward'])-.5*len(p['text']))
        results[d['key']]=dict(d,final=best['text'],direct=d['greedy'])
    return results
@torch.inference_mode()
def run(split):
    m=Network('models')
    if split=='val':preds=valresults()
    else:preds={r['key']:r for r in map(json.loads,open('runs/test-free.jsonl'))}
    stats=[]; start=time.time()
    for i,r in enumerate(records(split)):
        d=preds[r['key']]
        h=hidden(m,r)
        flags=difference(d['final'],d['direct'])[1]
        truth=difference(d['final'],r['ref'])[1]
        evidence=token_support(m,h,m.labels(d['final']))
        stats.extend([list(a)+[int(b),int(c)] for a,b,c in zip(evidence,flags,truth)])
        if (i+1)%50==0:print(i+1,round(time.time()-start,2),flush=True)
    Path('runs/support-'+split+'.json').write_text(json.dumps(stats))
    table(stats)
def table(stats):
    v,f,b,s,y=np.asarray(stats).T
    for title,q in [('greedy',v),('attention',(f+b)*.5),('mean',(v+f+b)/3),('visual',(v*2+f+b)/4),('minimum',np.minimum(v,(f+b)/2))]:
        print(title,len(y),int(y.sum()))
        for k in [.25,.35,.45,.55,.65,.75,.85,.90,.95]:
            keep=(np.exp(q)>=k)&(s==1)
            print(k,int(keep.sum()),round(float(y[keep].mean())*100,1) if np.any(keep) else '-',end=' / ')
        print()
if __name__=='__main__':run(sys.argv[1])
