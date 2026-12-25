from smallstudy import small
from microfetch import micro
from freshdata import choose
from pathlib import Path
import json
z=micro(); s=small()
people={k.split('_')[0] for k in z}
print('overlap',len(set(t[0]['speaker'] for t,v,e in s)&people),[sum(r['key'] in z for g in s for r in g[i]) for i in (0,1,2)])
print('prompt sizes',[(k,len(v),sum(map(len,v)),min(map(len,v)),max(map(len,v))) for k,v in json.load(open('mochi_zh/practice.json')).items()])
for f in ['runs/repeat-new.jsonl','runs/recheck15.jsonl']:
 a=list(map(json.loads,open(f)))
 for typ in ['epoch','epoch5','epoch15']:
    if typ in a[0]:print(f,typ,sum(r[typ]>0 for r in a))
print('overall CER',*[round(n/4379*100,2) for n in [3132,3134,2968,2958,2939,2914]])
print('rep CER',*[round(n/1561*100,2) for n in [1075,995,1008,941,990,930]])
