import json,math,itertools,sys
import numpy as np
import editdistance
from pathlib import Path
r=[json.loads(l) for l in open('runs/val-base-6-0.3.jsonl')]
def stats(d):
 c=d['paths'];h=[p['text'] for p in c]
 array=np.array([(p['ctc'],p['forward'],p['backward'],len(p['ids'])) for p in c])
 distance=np.array([[editdistance.eval(a,b) for b in h] for a in h],dtype=float)
 gd=np.array([editdistance.eval(d['greedy'],a) for a in h],dtype=float)
 err=np.array([editdistance.eval(a,d['ref']) for a in h])
 return array,distance,gd,err
data=[stats(d) for d in r]
def assess(c,r,l,t,g):
 w=np.array([c,(1-c)*(1-r),(1-c)*r,l])
 err=[]
 for a,d,gd,e in data:
  logits=a@w
  if t:
   prob=np.exp((logits-logits.max())/t)
   loss=d@(prob/prob.sum())+g*gd
   err.append(e[loss.argmin()])
  else:err.append(e[(logits-g*gd).argmax()])
 return (round(100*sum(err)/1894,3),sum(x==0 for x in err))
out=[]
for c,r,l,t,g in itertools.product([.1,.3,.5,.7],[0,.25,.5],[-.5,0,.5],[0,1.,2.5],[0,.2,.6]):
 e=assess(c,r,l,t,g)
 out.append((e[0],int(e[1]),(c,r,l,t,g)))
print('best',sorted(out)[:8])
for q in [(.3,.25,0,0,0),(.3,.25,0,1.,0),(.3,.25,0,2.5,.2),(.3,.25,0,2.5,0),(.5,.25,0,2.5,.2),(.5,.25,0,0,0),(.5,.5,0,0,0),(.1,.5,0,0,0)]:
 print(q,assess(*q))
