from experiment import *
from microfetch import micro
from mochi.phrase import PhraseBank
from collections import Counter
@torch.inference_mode()
def main():
    m=Network('models');rows=micro()
    bank=PhraseBank(m,sorted(set(rows.values())))
    stats=Counter()
    start=time.time()
    for i,(k,text) in enumerate(rows.items()):
        path=Path('data/micro')/(k+'.mp4')
        crops=read_crops(path)
        # Same pixels, number of frames, and speaker. Reverse before CNN and Conformer.
        x=prepare(crops,m.device)
        h=m.encode(x.flip(0)[None])
        y=m.ctc(h)[0]
        ranks=bank.rank(y)
        st,c=bank.decide(ranks)
        hit=ranks[0].text==text
        stats.update(clips=1,first=int(hit),top3=int(text in [r.text for r in ranks[:3]]),single=int(st=='candidate'),correct=int(hit and st=='candidate'),ambiguous=int(st=='ambiguous'),unknown=int(st=='unknown'))
        if (i+1)%30==0:print(i+1,round(time.time()-start,1),flush=True)
    print(stats)
    Path('runs/order-control.json').write_text(json.dumps(stats))
if __name__=='__main__':main()
