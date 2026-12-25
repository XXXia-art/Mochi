from experiment import *
from mochi.phrase import PhraseBank
@torch.inference_mode()
def main(split,variant):
 m=Network('models')
 rows=[r for r in records(split) if r['short']]
 bank=PhraseBank(m,sorted(set(r['ref'] for r in rows)))
 data=[]
 start=time.time()
 for r in rows:
  path=Path('data/fresh'+split)/(r['key']+'.npy')
  if not path.exists():continue
  out=Path('features/fresh'+variant)/(r['key']+'.npy')
  if out.exists():h=torch.from_numpy(np.load(out))
  else:
   x=prepare(np.load(path),m.device,zoom=float(variant))
   h=m.encode(x[None])
   out.parent.mkdir(exist_ok=True,parents=True)
   np.save(out,h.numpy())
  y=m.ctc(h)[0]
  r['pred']=m.text(m.greedy(y))
  r['comp']=m.text(m.greedy(m.ctc(hidden(m,r))[0]))
  labels=torch.tensor(m.labels(r['ref']))
  r['nll']=float(torch.nn.functional.ctc_loss(y.log_softmax(-1)[:,None,:],labels,torch.tensor([len(y)]),torch.tensor([len(labels)])))
  ranked=bank.rank(y)
  r['top']=ranked[0].text==r['ref']
  s,c=bank.decide(ranked)
  r['hit']=s=='candidate' and r['top']
  r['f_accept']=bank.decide([t for t in ranked if t.text!=r['ref']])[0]=='candidate'
  data.append(r)
 print(split,variant,'total',len(data),summarize(data,'pred'),summarize(data,'comp'),'nll',np.mean([r['nll'] for r in data]),'top1',sum(r['top'] for r in data),'hit',sum(r['hit'] for r in data),'false',sum(r['f_accept'] for r in data),'time',round(time.time()-start,1),flush=True)
if __name__=='__main__':main(*sys.argv[1:])
