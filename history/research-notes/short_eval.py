from rep_eval import *
from smallstudy import small
def run():
    packs=small()
    dest=Path('runs/shortstudy.jsonl')
    s=list(map(json.loads,dest.open())) if dest.exists() else []
    start=time.time()
    m=Network('models')
    for i,(tr,va,te) in enumerate(packs):
        if i<len(s):continue
        assert len(set(v['ref'] for v in tr+va+te))==21
        t={}; states=learner(m,data(m,tr),data(m,va));exam=data(m,te)
        t['i']=i
        t['base']=score(m,exam,None)
        for limit in (5,15):
            state=states[limit]
            if not state['epoch']:q=t['base']
            elif limit==15 and state['epoch']==states[5]['epoch']:q=t['5']
            else:q=score(m,exam,state['layer'])
            t[str(limit)]=q
            t['epoch'+str(limit)]=state['epoch']
        with dest.open('a') as f:f.write(json.dumps(t)+'\n')
        s.append(t)
        print('done',i+1,len(packs),round(time.time()-start,1),flush=True)
    if len(s)==len(packs):summary(s)
if __name__=='__main__':run()
