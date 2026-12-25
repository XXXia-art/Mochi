from personalbench import *
from mochi.recognize import transcribe, difference
from mochi.phrase import PhraseBank
@torch.inference_mode()
def main():
    split='test'
    m=Network('models')
    baselines={d['key']:d for d in map(json.loads,Path('runs/test-free.jsonl').read_text().splitlines())}
    bank=PhraseBank(m,sorted(set(r['ref'] for r in records(split) if r['short'])))
    target=Path('runs/perbeam.jsonl')
    done={r['index'] for r in map(json.loads,target.read_text().splitlines())} if target.exists() else set()
    tasks=list(groups(split))
    start=time.time()
    for idx,(tr,va,te) in enumerate(tasks):
        if idx in done: continue
        cases=list(map(json.loads,Path('runs/personal.jsonl').read_text().splitlines()))
        if idx>=len(cases):print('more work needed');return
        op=Residual.load(f'runs/research-local-{idx}.pt') if cases[idx]['validation']['saved'] else None
        s=Counter()
        for row in te:
            h=hidden(m,row)
            if op:h=op(h)
            base=baselines[row['key']]
            if op:
                out=transcribe(m,h)
                text=out['text']
                direct=out['direct']
            else:text=base['final'];direct=base['direct']
            s.update(n=1,chars=len(row['ref']),base=editdistance.eval(row['ref'],base['final']),direct=editdistance.eval(row['ref'],direct),final=editdistance.eval(row['ref'],text),exact=int(text==row['ref']))
            if row['short']:
                ranked=bank.rank(m.ctc(h)[0]); st,choices=bank.decide(ranked); alt=bank.decide([r for r in ranked if r.text!=row['ref']])[0]
                hit=ranked[0].text==row['ref']
                s.update(closed_n=1,top1=int(hit),top3=int(row['ref'] in [z.text for z in ranked[:3]]),accept=int(st=='candidate'),correct=int(st=='candidate' and hit),false=int(alt=='candidate'))
        assert s['direct']==cases[idx]['personal']['errors']
        with target.open('a') as f:f.write(json.dumps(dict(index=idx,stats=s))+'\n')
        print(idx+1,'of',len(tasks),'elapsed',round(time.time()-start,1),flush=True)
    print(sum([Counter(x['stats']) for x in map(json.loads,target.read_text().splitlines())],Counter()))
if __name__=='__main__':main()
