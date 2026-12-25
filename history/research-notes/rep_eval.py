from freshdata import choose
from personalbench import *
from mochi.adapt import fit
from mochi.recognize import difference,transcribe
from benchmark import bootstrap
from copy import deepcopy
from pathlib import Path
def learner(m,tr,va):
    base=direct_errors(m,va)
    current={'errors':base['errors'],'layer':None,'epoch':0}
    states={}
    def assess(i,layer,loss):
        v=direct_errors(m,va,layer)
        if v['errors']<current['errors']:
            current.update(errors=v['errors'],layer=deepcopy(layer),epoch=i)
        if i in (5,15):states[i]=dict(current)
    fit(m,tr,epochs=15,batch=6,lr=.0015,callback=assess)
    return states
@torch.inference_mode()
def score(m,te,op):
    c=Counter()
    for x,ref in te:
        h=x[None]
        res=transcribe(m,h if op is None else op(h))
        keep=[ch!='□' for ch in res['supported']]
        correct=difference(res['text'],ref)[1]
        c.update(n=1,chars=len(ref),errors=difference(res['text'],ref)[0],exact=int(res['text']==ref),direct=difference(res['direct'],ref)[0],direct_ok=int(res['direct']==ref),out=len(correct),kept=sum(keep),correct=sum(a and b for a,b in zip(keep,correct)))
    return c
def summary(s):
    print('speakers',len(s))
    for key in ['base','5','15']:
        print(key,sum((Counter(q[key]) for q in s),Counter()))
    for a,b in [('5','base'),('15','base'),('15','5')]:
        print(a,b,bootstrap({i:{'y':v[a]['errors'],'x':v[b]['errors'],'n':v[a]['chars']} for i,v in enumerate(s)},'y','x','n'))
def main(split):
    packs=choose() if split=='new' else list(groups('test'))
    dest=Path('runs/repeat-'+split+'.jsonl')
    s=list(map(json.loads,dest.open())) if dest.exists() else []
    start=time.time()
    m=Network('models')
    for i,(tr,va,te) in enumerate(packs):
        if i<len(s):continue
        if not all((Path('features/base')/(x['key']+'.npy')).exists() for x in tr+va+te):
            print('more features needed',i+1);break
        t={}; states=learner(m,data(m,tr),data(m,va)); exam=data(m,te)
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
if __name__=='__main__':main(sys.argv[1])
