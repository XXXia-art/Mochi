from pool import *
from collections import Counter
from mochi.adapt import fit
from mochi.personal import direct_errors
def dev_split():
    fields=records('val')
    ss={r['speaker'] for r in fields}
    pool=enrollment('val',18)
    for s in sorted(ss):
       cal=[r for r in pool if r['speaker']==s]
       assert len(cal)==18
       tr,va=cal[:12],cal[12:16]
       te=[r for r in fields if r['speaker']==s]
       assert len({r['ref'] for r in tr+va})==16
       yield tr,va,te
def eval_methods(motion,lr=.0015,width=96,epochs=8,aux=0):
    m=Network('models')
    start=time.time()
    reports=[]
    for i,(tr,va,te) in enumerate(dev_split()):
        def feat(rows):
            with torch.no_grad():return [(hidden(m,v)[0],v['ref']) for v in rows]
        train=feat(tr[:motion]); va=feat(va); fields=feat(te)
        base=direct_errors(m,fields)
        valid=direct_errors(m,va)
        log=[dict(train=0,valid=valid['errors'],errors=base['errors'],exact=base['exact'],epoch=0)]
        @torch.no_grad()
        def assess(epoch,model,trainloss):
            score=direct_errors(m,fields,model)
            val=direct_errors(m,va,model)
            log.append(dict(train=trainloss,valid=val['errors'],errors=score['errors'],exact=score['exact'],epoch=epoch))
        fit(m,train,epochs=epochs,batch=min(6,len(train)),lr=lr,width=width,callback=assess,aux=aux)
        reports.append(dict(log=log,ref=base['characters'],valid_ref=valid['characters']))
        print(i+1,'of 11',round(time.time()-start,1),flush=True)
    name='devp-%d-%g-%d-%d-%g'%(motion,lr,width,epochs,aux)
    Path('runs/'+name+'.json').write_text(json.dumps(reports))
    print(name,'test',sum(r['ref'] for r in reports),'valid',sum(r['valid_ref'] for r in reports))
    for e in range(epochs+1):
       print(e,'valid',sum(r['log'][e]['valid'] for r in reports),'dev',sum(r['log'][e]['errors'] for r in reports),'dev-valid-selected',sum(min(r['log'][:e+1],key=lambda x:x['valid'])['errors'] for r in reports))
if __name__=='__main__':
 eval_methods(int(sys.argv[1]),float(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),float(sys.argv[5]))
