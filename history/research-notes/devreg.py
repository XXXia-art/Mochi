from ablate_person import *
import torch.nn.functional as F
@torch.no_grad()
def nll(net,data,op=None):
    s=0.;errors=0;num=0;exact=0
    for h,ref in data:
        y=net.ctc(h if op is None else op(h)).log_softmax(-1)
        txt=net.text(net.greedy(y))
        errors+=editdistance.eval(txt,ref);num+=len(ref);exact+=int(txt==ref)
        lab=net.labels(ref)
        ids=[0]+sorted(set(lab)); rev={v:i for i,v in enumerate(ids)}
        s+=float(F.ctc_loss(y[:,None,ids],torch.tensor([rev[x] for x in lab]),torch.tensor([len(y)]),torch.tensor([len(lab)]),reduction='sum'))
    return dict(ce=s/num,errors=errors,cer=errors/num,exact=exact,total=num)
def run(motion,epoch,lr,aux=0,width=96):
    m=Network('models')
    reports=[]
    t0=time.time()
    name='sel-%d-%d-%g-%g-%d'%(motion,epoch,lr,aux,width)
    f=Path('runs')/(name+'.jsonl')
    if f.exists():reports=list(map(json.loads,f.open()))
    for i,(tr,va,te) in enumerate(dev_split()):
        if i<len(reports): continue
        def feat(rows):
            with torch.no_grad():return [(hidden(m,v)[0],v['ref']) for v in rows]
        train=feat(tr[:motion]); valid=feat(va); fields=feat(te)
        log=[dict(epoch=0,va=nll(m,valid),te=nll(m,fields))]
        @torch.no_grad()
        def assess(k,layer,loss):
            log.append(dict(epoch=k,va=nll(m,valid,layer),te=nll(m,fields,layer)))
        fit(m,train,epochs=epoch,batch=min(6,len(train)),lr=lr,width=width,aux=aux,callback=assess)
        reports.append(log)
        with f.open('a') as out:out.write(json.dumps(log)+'\n')
        print(name,i+1,'of 11',round(time.time()-t0,2),flush=True)
    summary(reports)
def summary(reports):
    print('epoch va te cer_gate ce_gate mixed-gate')
    for e in range(len(reports[0])):
        line=[e,sum(r[e]['va']['errors'] for r in reports),sum(r[e]['te']['errors'] for r in reports)]
        for w in [0,.01,.1,.25,1,1000]:
            total=0
            for r in reports:
                base=r[0]['va']
                cand=[u for u in r[:e+1] if u['epoch']==0 or u['va']['errors']<base['errors']]
                best=min(cand,key=lambda u:u['va']['cer']+w*u['va']['ce'])
                total+=best['te']['errors']
            line.append(total)
        print(*line)
if __name__=='__main__':run(int(sys.argv[1]),int(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]))
