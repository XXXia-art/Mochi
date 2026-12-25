import json,glob,editdistance as ed,sys
from collections import Counter
for f in glob.glob('runs/*.jsonl'):
 ds=[json.loads(l) for l in open(f)]
 print(f,len(ds))
 n=sum(len(d['ref']) for d in ds)
 if not n:continue
 for method in ['greedy','forward','hyp','oracle']:
  def key(d):
   return d[method] if method!='oracle' else min([p['text'] for p in d['paths']],key=lambda s:ed.eval(s,d['ref']))
  print(method,sum(len(key(d)) for d in ds),round(100*sum(ed.eval(key(d),d['ref']) for d in ds)/n,2),sum(key(d)==d['ref'] for d in ds))
 print('unknown chars',sum('□' in d['hyp'] for d in ds))
