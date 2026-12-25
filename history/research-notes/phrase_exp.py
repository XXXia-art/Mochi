from experiment import *
from mochi.phrase import PhraseBank
@torch.inference_mode()
def run(split):
 m=Network('models')
 rows=[r for r in records(split) if r['short']]
 bank=PhraseBank(m,sorted(set(d['ref'] for d in rows)))
 print('size',len(bank.bank),len(rows))
 res=[]
 for i,row in enumerate(rows):
  y=m.ctc(hidden(m,row))[0]
  for mix in [0,.6,1.]:
   cand=bank.rank(y,mix)
   place=[r.text for r in cand].index(row['ref'])
   unknown=[r for r in cand if r.text!=row['ref']]
   def d(top):
    return [top[0].extra,(top[1].cost-top[0].cost)/len(top[0].text)]
   res.append(dict(i=i,place=place,known=d(cand),unknown=d(unknown),mix=mix,length=len(row['ref'])))
 Path('runs/'+split+'-phrase.json').write_text(json.dumps(res))
 for mix in [0,.6,1.]:
  sub=[r for r in res if r['mix']==mix]
  print(mix,'top1',sum(d['place']==0 for d in sub),'top3',sum(d['place']<3 for d in sub))
  for cat in ['known','unknown']:
   print(cat, np.percentile([d[cat] for d in sub],[0,5,15,50,85,95,100],axis=0).round(2).tolist())
if __name__=='__main__':run(sys.argv[1])
