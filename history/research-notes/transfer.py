from pool import *
from mochi.personal import calibrate,direct_errors
from mochi.adapt import Residual
m=Network('models')
def data(rows):
 return [(hidden(m,r)[0],r['ref']) for r in rows]
def learn():
 samples=enrollment('val',18)
 nsp=len(set(x['speaker'] for x in samples))
 test=records('test')
 forbidden={r['ref'] for r in test}
 first=[r for r in samples[:14*nsp] if r['ref'] not in forbidden]
 exclude=forbidden|{r['ref'] for r in first}
 second=[r for r in samples[14*nsp:] if r['ref'] not in exclude]
 print(len(first),len(second),flush=True)
 start=time.time()
 log=calibrate(m,data(first),data(second),'runs/research.pt',epochs=5,lr=.0015,progress=lambda s:print(s,round(time.time()-start,2),flush=True))
 print(log,flush=True)
 Path('runs/cal.json').write_text(json.dumps(log))
@torch.inference_mode()
def evaluate():
 op=Residual.load('runs/research.pt')
 for split in ['val','test']:
  rows=records(split)
  for flag in [None,True,False]:
   x=data([r for r in rows if flag is None or r['short']==flag])
   print(split,flag,'direct',direct_errors(m,x),'cal',direct_errors(m,x,op),flush=True)
if sys.argv[1]=='train':learn()
else:evaluate()
