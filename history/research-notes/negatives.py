from experiment import *
from microfetch import micro
from mochi.phrase import PhraseBank
from collections import Counter
@torch.inference_mode()
def main():
    m=Network('models')
    choices=Path('mochi_zh/phrases.txt').read_text().splitlines()
    bank=PhraseBank(m,choices)
    groups=[('test',[r for r in records('test') if r['short']]),('micro',[dict(key=k,ref=v,path=Path('data/micro')/(k+'.mp4')) for k,v in micro().items()])]
    results={}
    for title,rows in groups:
        tally=Counter(); sub=Counter()
        table=Counter()
        for r in rows:
            if r['ref'] in choices:tally['eligible']+=1;continue
            h=hidden(m,r); y=m.ctc(h)[0]
            ranked=bank.rank(y)
            st,ls=bank.decide(ranked)
            tally[st]+=1
            if len(r['ref'])<=5:sub[st]+=1
            if st=='candidate':table[len(ls[0].text)]+=1
        print(title,tally,'<=5',sub,table,flush=True)
        results[title]={'all':tally,'short':sub,'length':table}
    Path('runs/negatives.json').write_text(json.dumps(results))
if __name__=='__main__':main()
