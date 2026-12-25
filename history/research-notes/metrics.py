import json,sys,collections,random
from pathlib import Path
import numpy as np
import editdistance
sys.path.insert(0,'mochi_zh')
from mochi.recognize import difference
from mochi.phrase import pronunciation
def bootstrap(rows,key,y,x,n,seed=241224):
    byspeaker=collections.defaultdict(lambda:np.zeros(3))
    for r in rows:byspeaker[r[key]]+=[r[y],r[x],r[n]]
    data=np.stack(list(byspeaker.values()))
    agg=data.sum(0)
    idx=np.random.default_rng(seed).integers(0,len(data),(20000,len(data)))
    nums=data[idx].sum(1)
    print(len(data),'speakers',agg.tolist(),np.round(np.array([agg[0],agg[1],agg[0]-agg[1]])/agg[2]*100,2),'delta CI',np.round(100*np.quantile((nums[:,0]-nums[:,1])/nums[:,2],[.025,.975]),2), 'lower/same/higher', np.sum(data[:,0]<data[:,1]),np.sum(data[:,0]==data[:,1]),np.sum(data[:,0]>data[:,1]))
def read(f):return [json.loads(l) for l in open('runs/'+f+'.jsonl')]
def charstats(rows,a='final',b='direct'):
    vals=[]
    stats=collections.Counter()
    for r in rows:
        final=r[a];direct=r[b];ref=r['ref']
        den=len(ref)
        agree=difference(final,direct)[1]
        corr=difference(final,ref)[1]
        stats.update(t=len(final),agree=sum(agree),correct=sum(corr),agree_correct=sum(m and n for m,n in zip(agree,corr)),r=den,phon_err=editdistance.eval(pronunciation(final),pronunciation(ref)),phon_d=editdistance.eval(pronunciation(direct),pronunciation(ref)),fail=int(all(agree) and final!=ref),same=int(final==direct),same_correct=int(final==direct==ref),agree_all=int(all(agree)),n=1)
        vals.append(dict(speaker=r['speaker'],final=editdistance.eval(final,ref),direct=editdistance.eval(direct,ref),n=den))
    print('agreement',stats)
    print('accuracy all %.2f agree %.2f disagree %.2f phon cer %.2f'%(100*stats['correct']/stats['t'],100*stats['agree_correct']/stats['agree'],100*(stats['correct']-stats['agree_correct'])/(stats['t']-stats['agree']),100*stats['phon_err']/stats['r']))
    bootstrap(vals,'speaker','final','direct','n')
def report():
    rows=read('test-free')
    charstats(rows)
    for flag in (True,False):charstats([r for r in rows if r['short']==flag])
    closed=json.load(open('runs/test-closed-face0.json'))
    bootstrap(closed,'speaker','phonorm_1','char_1','n')
    bootstrap(closed,'speaker','phonorm_1','norm_1','n')
    from microfetch import micro
    sub=[dict(r,speaker=k.split('_')[0]) for r,k in zip(json.load(open('runs/microbench.json')),micro())]
    bootstrap(sub,'speaker','final_1','raw_1','n')
    bootstrap(sub,'speaker','final_1','norm_1','n')
    personal=read('personal')
    info=[dict(speaker=r['idx'],final=r['personal']['errors'],raw=r['raw']['errors'],n=r['raw']['characters']) for r in personal]
    print('personal CTC',len(info),sum(r['validation']['saved'] for r in personal))
    bootstrap(info,'speaker','final','raw','n')
    if Path('runs/perbeam.jsonl').exists():
      cases=read('perbeam')
      print('personal beam',len(cases))
      bootstrap([dict(speaker=r['index'],**r['stats']) for r in cases],'speaker','final','base','chars')
if __name__=='__main__':report()
