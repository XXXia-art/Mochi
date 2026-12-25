import json,math,sys
import numpy as np,editdistance
sets=[[json.loads(l) for l in open('runs/val-'+x+'base-6-0.3.jsonl')] for x in ('','lm0.22-')]
for d,e in zip(*sets):assert d['key']==e['key']
N=1894
def grid(dset):
 vals=[]
 for c in [.1,.3,.5]:
  for r in [0,.25,.5]:
   for l in [-.5,0,.5,1,1.5,2,2.5]:
    for b in [0,.25,.5,.75,1]:
     x=lambda p:p['ctc']*c+(1-c)*((1-r)*p['forward']+r*p['backward'])+l*len(p['text'])+b*p['prior']
     hyps=[max(d['paths'],key=x)['text'] for d in dset]
     vals.append((round(100*sum(editdistance.eval(h,d['ref']) for h,d in zip(hyps,dset))/N,3),sum(h==d['ref'] for h,d in zip(hyps,dset)),sum(map(len,hyps)),c,r,l,b))
 print(sorted(vals)[:4])
grid(sets[1])
allset=[dict(key=d['key'],ref=d['ref'],paths=d['paths']+e['paths']) for d,e in zip(*sets)]
grid(allset)
