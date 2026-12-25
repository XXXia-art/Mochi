from ablate_person import *
from mochi.phrase import pronunciation
def counted(train):
    chars=Counter(c for v in train for c in v['ref'])
    phones=Counter(c for v in train for c in pronunciation(v['ref']))
    return chars,phones
@torch.inference_mode()
def main():
    m=Network('models')
    letters=m.tokens
    phones=[pronunciation(x)[0] if i>=2 and i!=m.eos else None for i,x in enumerate(letters)]
    base=[]
    origin=Counter()
    for tr,va,fields in dev_split():
        a,b=counted(tr)
        bumps=[torch.tensor([a[l] for l in letters]).float(),torch.tensor([b[k] for k in phones]).float()]
        for j,z in enumerate(bumps):
            z=torch.log1p(z)
            bumps[j]=z
        for row in fields:
            h=hidden(m,row)
            scores=m.ctc(h)[0]
            ref=row['ref']
            origin['chars']+=len(ref)
            origin['raw']+=editdistance.eval(ref,m.text(m.greedy(scores)))
            for typ,offset in enumerate(bumps):
                for factor in [.3,.5,.75,1,1.25,1.5,2.]:
                    logits=scores+offset*factor
                    txt=m.text(m.greedy(logits))
                    origin[(typ,factor)]+=editdistance.eval(ref,txt)
            mask=torch.zeros_like(scores[0]);mask[0]=1
            for factor in [-1,-.5,-.2,.25,.5,1]:
                txt=m.text(m.greedy(scores+mask*factor))
                origin[('blank',factor)]+=editdistance.eval(ref,txt)
    print(origin)
if __name__=='__main__':main()
