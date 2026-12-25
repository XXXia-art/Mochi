from experiment import *
from mochi.phrase import PhraseBank
from dataclasses import asdict
@torch.inference_mode()
def gather():
 m=Network('models')
 rows=[r for r in records('val') if r['short']]
 bank=PhraseBank(m,sorted(set(d['ref'] for d in rows)))
 allscores=[]
 for row in rows:
  h=hidden(m,row);y=m.ctc(h)[0]
  candidates=bank.rank(y,1.)
  logits=y.log_softmax(-1)
  lens=len(m.greedy(y))
  scores=[dict(i=k,c=d.cost,x=d.extra,l=len(d.text),r=int(d.text==row['ref'])) for k,d in enumerate(candidates)]
  allscores.append(dict(scores=scores,ll=-logits.max(-1).values.sum().item(),L=lens,T=y.size(0),soft=(1-logits[:,0].exp()).sum().item()))
 Path('runs/diagnostics.json').write_text(json.dumps(allscores))
if __name__=='__main__':gather()
