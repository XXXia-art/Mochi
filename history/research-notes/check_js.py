from experiment import *
from mochi.phrase import PhraseBank
from collections import Counter
@torch.inference_mode()
def run(folder):
    rows=[r for r in records('test') if r['short']]
    model=Network('models')
    bank=PhraseBank(model,sorted({r['ref'] for r in rows}))
    c=Counter()
    for r in rows:
        k=r['key']
        if not (Path('data/fulltest')/(k+'.mp4')).exists():continue
        img=Path('data')/folder/(k+'.npy')
        if not img.exists():
            c.update(missing=1,penalty=len(r['ref']));continue
        dest=Path('features')/folder/(k+'.npy');dest.parent.mkdir(exist_ok=True,parents=True)
        if not dest.exists():
            h=model.encode(prepare(np.load(img),model.device)[None]);np.save(dest,h.numpy())
        else:h=torch.from_numpy(np.load(dest))
        y=model.ctc(h)[0]
        predicted=model.text(model.greedy(y));rank=bank.rank(y)
        status,opts=bank.decide(rank)
        wrong=bank.decide([z for z in rank if z.text!=r['ref']])[0]
        hit=rank[0].text==r['ref']
        c.update(n=1,chars=len(r['ref']),errors=editdistance.eval(predicted,r['ref']),top1=int(hit),correct=int(hit and status=='candidate'),accepted=int(status=='candidate'),outside=int(wrong=='candidate'))
    print(folder,c,flush=True)
if __name__=='__main__':run(sys.argv[1])
