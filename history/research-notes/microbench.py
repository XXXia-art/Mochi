from experiment import *
from mochi.phrase import PhraseBank
from mochi.recognize import transcribe
from microfetch import micro
from collections import Counter
@torch.inference_mode()
def main():
 m=Network('models')
 rows=micro()
 bank=PhraseBank(m,sorted(set(rows.values())))
 print('bank',len(bank.bank),'clips',len(rows),'people',len(set(k[:3] for k in rows)),flush=True)
 stats=[]
 start=time.time()
 for i,(k,text) in enumerate(rows.items()):
    row=dict(key=k,path=Path('data/micro/'+k+'.mp4'))
    h=hidden(m,row)
    y=m.ctc(h)[0]
    score=Counter({'n':1,'length':len(text),'chars':len(text)})
    direct=m.text(m.greedy(y))
    score['ctc_error']=editdistance.eval(direct,text)
    score['direct_exact']=int(direct==text)
    for mix,norm,tag in [(0.,False,'raw'),(0.,True,'norm'),(1.,True,'final')]:
        ranked=bank.rank(y,mix,norm)
        ix=next(j for j,v in enumerate(ranked) if v.text==text)
        score[tag+'_1']=int(ix==0)
        score[tag+'_3']=int(ix<3)
    st,li=bank.decide(ranked)
    opp,others=bank.decide([r for r in ranked if r.text!=text])
    score['hit']=int(st=='candidate' and li[0].text==text)
    score['err']=int(st=='candidate' and li[0].text!=text)
    score['amb']=int(st=='ambiguous')
    score['reject']=int(st=='unknown')
    score['wrong_accept']=int(opp=='candidate')
    score['wrong_suggest']=int(bool(others))
    stats.append(score)
    if i%25==24:print(i+1,round(time.time()-start,1),flush=True)
 print('all',sum(stats,Counter()))
 print('<=5',sum([v for v in stats if v['length']<=5],Counter()))
 Path('runs/microbench.json').write_text(json.dumps(stats))
if __name__=='__main__':main()
