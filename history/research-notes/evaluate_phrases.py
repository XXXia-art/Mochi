from experiment import *
from mochi.phrase import PhraseBank
from collections import Counter
@torch.inference_mode()
def evaluate(split,fromface=False):
 rows=[r for r in records(split) if r['short']]
 m=Network('models')
 bank=PhraseBank(m,sorted(set(r['ref'] for r in rows)))
 print('bank',len(bank.bank))
 tallies=[]
 details=[]
 for row in rows:
  if fromface:
    path=Path('data/roi'+split)/(row['key']+'.npy')
    if not path.exists():continue
    h=m.encode(prepare(np.load(path),m.device)[None])
  else:h=hidden(m,row)
  y=m.ctc(h)[0]
  stats=dict(n=1,length=len(row['ref']),speaker=row['speaker'])
  for mix,norm,tag in [(0.,False,'char'),(1.,False,'phone'),(0.,True,'norm'),(1.,True,'phonorm')]:
    rank=bank.rank(y,mix,norm)
    pos=next(k for k,r in enumerate(rank) if r.text==row['ref'])
    stats[tag+'_1']=int(pos==0)
    stats[tag+'_3']=int(pos<3)
    if tag=='phonorm':
      a,found=bank.decide(rank)
      b,others=bank.decide([r for r in rank if r.text!=row['ref']])
      stats['accept']=int(a=='candidate')
      stats['hit']=int(a=='candidate' and pos==0)
      stats['ambiguous']=int(a=='ambiguous')
      stats['reject']=int(a=='unknown')
      stats['false_accept']=int(b=='candidate')
      stats['false_suggest']=int(bool(others))
  details.append(stats)
  tallies.append(Counter({k:v for k,v in stats.items() if k!='speaker'}))
 print('total',sum(tallies,Counter()))
 print('up to 8',sum((r for r in tallies if r['length']<=8),Counter()))
 Path(f'runs/{split}-closed-face{int(fromface)}.json').write_text(json.dumps(details))
if __name__=='__main__':evaluate(sys.argv[1],len(sys.argv)>2)
