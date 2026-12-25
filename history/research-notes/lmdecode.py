from experiment import *
from mochi.search import search
from mochi.mandarin_lm import MandarinLM
from dataclasses import asdict
from collections import Counter
@torch.inference_mode()
def run(split,mode,limit=None,beam=6,ctc=.30):
    rows=records(split)[:limit];m=Network('models')
    start=time.time()
    lm=MandarinLM(m,"models"); lw=float(os.getenv("LW",".22"))
    output=Path('runs')/f'{split}-lm{lw}-{mode}-{beam}-{ctc}.jsonl'
    output.parent.mkdir(exist_ok=True)
    with output.open('w') as f:
        for i,row in enumerate(rows):
            h=hidden(m,row,mode)
            logits=m.ctc(h)[0]
            greedy=m.text(m.greedy(logits))
            path=search(m,h,logits,beam=beam,ctc_weight=ctc,lm=lm,lm_weight=lw)
            row['greedy']=greedy
            row['hyp']=m.text(path[0].ids) if path else greedy
            row['forward']=m.text(max(path,key=lambda v:v.rank(ctc,0)).ids) if path else greedy
            print(json.dumps(dict(key=row['key'],hyp=row['hyp'],forward=row['forward'],ref=row['ref'],greedy=greedy,paths=[{**asdict(p),'text':m.text(p.ids)} for p in path]),ensure_ascii=False),file=f,flush=True)
            if (i+1)%10==0 or i+1==len(rows):
                print(i+1,*[summarize(rows[:i+1],k) for k in ['greedy','forward','hyp']],round(time.time()-start,1),flush=True)
    for short in [True,False]:
        print(short,*[summarize([d for d in rows if d['short']==short],k) for k in ['greedy','forward','hyp']])
if __name__=='__main__':run(sys.argv[1],sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else None,int(sys.argv[4]) if len(sys.argv)>4 else 6,float(sys.argv[5]) if len(sys.argv)>5 else .30)
